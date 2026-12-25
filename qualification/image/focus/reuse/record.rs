// Guest publisher only. fd 9 is pre-opened for binary records by the test harness.
fn record(op: usize, ptr: NonNull<u8>, size: usize, alignment: usize) {
    let data = [op, ptr.as_ptr() as usize, size, alignment];
    unsafe { libc::write(9, data.as_ptr().cast(), std::mem::size_of_val(&data)); }
}
