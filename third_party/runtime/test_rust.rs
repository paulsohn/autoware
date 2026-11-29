// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0

#[test]
fn unwinds_a_panic() {
    let error = std::panic::catch_unwind(|| panic!("runtime unwind probe")).unwrap_err();
    assert_eq!(error.downcast_ref::<&str>(), Some(&"runtime unwind probe"));
}

#[test]
fn captures_a_backtrace() {
    let trace = std::backtrace::Backtrace::force_capture();
    assert_eq!(trace.status(), std::backtrace::BacktraceStatus::Captured);
}
