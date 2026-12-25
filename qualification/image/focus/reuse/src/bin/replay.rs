// Read allocate/free events from an isolated publisher. Never dereference a guest address.
use std::{alloc::Layout, collections::HashMap, io::{self, BufRead}};
fn main() {
    let mut buf = Vec::<u8>::with_capacity(128 << 20);
    let mut pool = rlsf::Tlsf::<u32,u64,28,64>::new();
    let _ = pool.insert_free_block(buf.spare_capacity_mut());
    let mut live = HashMap::new();
    for line in io::stdin().lock().lines() {
        let line = line.unwrap();
        let mut fields = line.split_whitespace().map(|x| x.parse::<usize>().unwrap());
        let (key, size) = (fields.next().unwrap(), fields.next().unwrap());
        if size == 0 {
            // Remove exactly once. Every allocation below uses internal alignment 1.
            unsafe { pool.deallocate(live.remove(&key).unwrap(), 1) };
        } else {
            let ptr = pool.allocate(Layout::from_size_align(size + 24, 1).unwrap()).unwrap();
            assert!(live.insert(key,ptr).is_none());
            println!("{}",ptr.as_ptr() as usize);
        }
    }
    // The native publisher can exit with history still in the pool.
}
