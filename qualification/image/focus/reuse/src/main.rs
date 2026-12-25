// Match agnocast_heaphook/src/tlsf.rs on x86-64. Only relative offsets matter.
use std::{alloc::Layout, collections::VecDeque, ptr::NonNull};
type Pool<'a> = rlsf::Tlsf<'a, u32, u64, 28, 64>;
fn alloc(pool: &mut Pool, bytes: usize) -> NonNull<u8> {
    pool.allocate(Layout::from_size_align(8 + bytes + 16, 1).unwrap()).unwrap()
}
fn main() {
    let mut buf = Vec::<u8>::with_capacity(128 << 20);
    let mut pool = Pool::new();
    let _ = pool.insert_free_block(buf.spare_capacity_mut());
    let args: Vec<usize> = std::env::args().skip(1).map(|v|v.parse().unwrap()).collect();
    let (size, rounds, depth) = (args[0], args[1], args[2]);
    let mut live = VecDeque::new();
    for _ in 0..rounds {
        let mut group = Vec::new();
        // A zero denotes the measured payload. Other arguments are neighboring requests.
        for n in args[3..].iter().copied() {
            let ptr = alloc(&mut pool, if n == 0 {size} else {n});
            if n == 0 { println!("{}", ptr.as_ptr() as usize); }
            group.push(ptr);
        }
        live.push_back(group);
        if live.len() > depth {
            for ptr in live.pop_front().unwrap().into_iter().rev() {
                // Every item belongs to this pool, has alignment 1 and is released once.
                unsafe {pool.deallocate(ptr, 1)};
            }
        }
    }
}
