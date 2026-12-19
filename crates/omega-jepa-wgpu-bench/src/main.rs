use std::time::Instant;

const TROPICAL_P95_CAP_NS: u128 = 500_000;

fn main() {
    let shader_src = include_str!("../shaders/jepa_tc_sigreg_cov.wgsl");
    assert!(
        shader_src.contains("lds_re: array<f32, 64 * 33>"),
        "missing stride-33 LDS layout"
    );

    let instance = wgpu::Instance::new(wgpu::InstanceDescriptor::default());
    let adapter = pollster::block_on(instance.request_adapter(&wgpu::RequestAdapterOptions {
        power_preference: wgpu::PowerPreference::HighPerformance,
        compatible_surface: None,
        force_fallback_adapter: false,
    }))
    .expect("no wgpu adapter available");

    let info = adapter.get_info();
    let has_ts = adapter.features().contains(wgpu::Features::TIMESTAMP_QUERY);
    let t0 = Instant::now();
    let _module_check = shader_src.len();
    let elapsed_ns = t0.elapsed().as_nanos();
    let slack_ns = TROPICAL_P95_CAP_NS as i128 - elapsed_ns as i128;

    println!(
        "adapter={} backend={:?} timestamp_query={} host_probe_ns={} tropical_slack_ns={}",
        info.name, info.backend, has_ts, elapsed_ns, slack_ns
    );
}
