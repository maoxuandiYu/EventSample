//! Narrow C ABI for the original MIT-licensed AlertSafe crates. No codec edits.
use alertsafe_rules::{Agg, Rule, Series, Cmp};
use alertsafe_codec::{compress_with, decode, Options};
use std::{slice,ptr};

#[no_mangle]
pub unsafe extern "C" fn compress_day(
    input: *const f64, n: usize, interval: i64, spec: *const i64, m: usize,
    bound: f64, slack: f64, out: *mut u8, limit: usize, rec: *mut f64
) -> usize {
    let series = Series::new((0..n as i64).map(|i| i * interval).collect(),
                             slice::from_raw_parts(input, n).to_vec());
    let mut rules = vec![];
    for line in slice::from_raw_parts(spec, 3*m).chunks_exact(3) {
        let agg = if line[0] == 1 { Agg::Last } else { Agg::AvgOverTime };
        let op = [Cmp::Gt, Cmp::Ge, Cmp::Lt, Cmp::Le][line[1] as usize];
        rules.push(Rule::new(format!("rule{}", rules.len()), agg, interval*line[0], op, line[2] as f64));
    }
    let options = Options { max_error:bound, slack, ..Options::default() };
    let encoded = compress_with(&series, &rules, &series.ts, options);
    assert_eq!(encoded.chunks.len(), 1);
    let bytes = &encoded.chunks[0].bytes;
    if bytes.len() > limit { return 0; }
    let values = encoded.decode();
    assert_eq!(values.len(), n);
    ptr::copy_nonoverlapping(bytes.as_ptr(), out, bytes.len());
    ptr::copy_nonoverlapping(values.as_ptr(), rec, n);
    bytes.len()
}

#[no_mangle]
pub unsafe extern "C" fn decode_day(input: *const u8, len: usize, rec: *mut f64, n:usize)->bool{
    let result=std::panic::catch_unwind(||decode(slice::from_raw_parts(input,len)));
    if let Ok(v)=result {
        if v.len()==n {
            ptr::copy_nonoverlapping(v.as_ptr(),rec,n);
            return true;
        }
    }
    false
}
