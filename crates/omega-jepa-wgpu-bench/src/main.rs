use bytemuck::{Pod, Zeroable};
use std::time::Instant;
use wgpu::util::DeviceExt;

const TROPICAL_P95_CAP_NS: u128 = 500_000;

#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct Params {
    n_samples: u32,
    dim: u32,
    n_slices: u32,
    n_knots: u32,
    t_max: f32,
    gauss_lam: f32,
    _pad0: u32,
    _pad1: u32,
}

fn main() {
    let shader_src = include_str!("../shaders/jepa_tc_sigreg_cov.wgsl");
    assert!(
        shader_src.contains("lds_re: array<f32, 2112>"),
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
    let supports_ts = adapter.features().contains(wgpu::Features::TIMESTAMP_QUERY);
    let required_features = if supports_ts {
        wgpu::Features::TIMESTAMP_QUERY | (adapter.features() & wgpu::Features::TIMESTAMP_QUERY_INSIDE_ENCODERS)
    } else {
        wgpu::Features::empty()
    };

    let (device, queue) = pollster::block_on(adapter.request_device(
        &wgpu::DeviceDescriptor {
            label: Some("omega-jepa-wgpu-bench"),
            required_features,
            required_limits: wgpu::Limits::default(),
            memory_hints: wgpu::MemoryHints::Performance,
        },
        None,
    ))
    .expect("failed to create wgpu device");
    let device_features = device.features();
    let can_write_ts = device_features.contains(wgpu::Features::TIMESTAMP_QUERY_INSIDE_ENCODERS);

    let module = device.create_shader_module(wgpu::ShaderModuleDescriptor {
        label: Some("jepa_tc_sigreg_cov"),
        source: wgpu::ShaderSource::Wgsl(shader_src.into()),
    });

    let n_samples = 256u32;
    let dim = 16u32;
    let n_slices = 4u32;

    let params = Params {
        n_samples,
        dim,
        n_slices,
        n_knots: 17,
        t_max: 3.0,
        gauss_lam: 1.0,
        _pad0: 0,
        _pad1: 0,
    };

    let residuals: Vec<f32> = (0..(n_samples * dim))
        .map(|i| (((i % 19) as f32) - 9.0) * 0.05)
        .collect();
    let mut slices = vec![0.0f32; (n_slices * dim) as usize];
    for s in 0..n_slices {
        slices[(s * dim + (s % dim)) as usize] = 1.0;
    }
    let out_len = (n_slices as usize) * std::mem::size_of::<f32>();

    let params_buf = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
        label: Some("params"),
        contents: bytemuck::bytes_of(&params),
        usage: wgpu::BufferUsages::UNIFORM,
    });
    let res_buf = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
        label: Some("residuals"),
        contents: bytemuck::cast_slice(&residuals),
        usage: wgpu::BufferUsages::STORAGE,
    });
    let slices_buf = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
        label: Some("slices"),
        contents: bytemuck::cast_slice(&slices),
        usage: wgpu::BufferUsages::STORAGE,
    });
    let out_buf = device.create_buffer(&wgpu::BufferDescriptor {
        label: Some("out_ep"),
        size: out_len as u64,
        usage: wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_SRC,
        mapped_at_creation: false,
    });
    let readback_buf = device.create_buffer(&wgpu::BufferDescriptor {
        label: Some("readback"),
        size: out_len as u64,
        usage: wgpu::BufferUsages::MAP_READ | wgpu::BufferUsages::COPY_DST,
        mapped_at_creation: false,
    });

    let pipeline = device.create_compute_pipeline(&wgpu::ComputePipelineDescriptor {
        label: Some("jepa_tc_sigreg_pipeline"),
        layout: None,
        module: &module,
        entry_point: Some("main"),
        compilation_options: wgpu::PipelineCompilationOptions::default(),
        cache: None,
    });

    let bind_group = device.create_bind_group(&wgpu::BindGroupDescriptor {
        label: Some("jepa_tc_sigreg_bg"),
        layout: &pipeline.get_bind_group_layout(0),
        entries: &[
            wgpu::BindGroupEntry { binding: 0, resource: params_buf.as_entire_binding() },
            wgpu::BindGroupEntry { binding: 1, resource: res_buf.as_entire_binding() },
            wgpu::BindGroupEntry { binding: 2, resource: slices_buf.as_entire_binding() },
            wgpu::BindGroupEntry { binding: 3, resource: out_buf.as_entire_binding() },
        ],
    });

    let query_set = if supports_ts {
        Some(device.create_query_set(&wgpu::QuerySetDescriptor {
            label: Some("ts_queries"),
            ty: wgpu::QueryType::Timestamp,
            count: 2,
        }))
    } else {
        None
    };
    let ts_resolve_buf = query_set.as_ref().map(|_| {
        device.create_buffer(&wgpu::BufferDescriptor {
            label: Some("ts_resolve"),
            size: 16,
            usage: wgpu::BufferUsages::QUERY_RESOLVE | wgpu::BufferUsages::COPY_SRC,
            mapped_at_creation: false,
        })
    });
    let ts_read_buf = query_set.as_ref().map(|_| {
        device.create_buffer(&wgpu::BufferDescriptor {
            label: Some("ts_read"),
            size: 16,
            usage: wgpu::BufferUsages::MAP_READ | wgpu::BufferUsages::COPY_DST,
            mapped_at_creation: false,
        })
    });

    let t0 = Instant::now();
    let mut encoder = device.create_command_encoder(&wgpu::CommandEncoderDescriptor {
        label: Some("jepa_dispatch"),
    });
    if let Some(qs) = query_set.as_ref() {
        if can_write_ts { encoder.write_timestamp(qs, 0); }
    }
    {
        let mut cpass = encoder.begin_compute_pass(&wgpu::ComputePassDescriptor {
            label: Some("jepa_pass"),
            timestamp_writes: None,
        });
        cpass.set_pipeline(&pipeline);
        cpass.set_bind_group(0, &bind_group, &[]);
        cpass.dispatch_workgroups(n_slices, 1, 1);
    }
    if can_write_ts {
        if let Some(qs) = query_set.as_ref() {
            encoder.write_timestamp(qs, 1);
            encoder.resolve_query_set(qs, 0..2, ts_resolve_buf.as_ref().unwrap(), 0);
            encoder.copy_buffer_to_buffer(ts_resolve_buf.as_ref().unwrap(), 0, ts_read_buf.as_ref().unwrap(), 0, 16);
        }
    }
    encoder.copy_buffer_to_buffer(&out_buf, 0, &readback_buf, 0, out_len as u64);
    queue.submit(Some(encoder.finish()));

    let (tx, rx) = std::sync::mpsc::channel();
    readback_buf.slice(..).map_async(wgpu::MapMode::Read, move |r| {
        let _ = tx.send(r);
    });
    device.poll(wgpu::Maintain::Wait);
    rx.recv().unwrap().expect("readback map failed");

    let host_elapsed_ns = t0.elapsed().as_nanos();
    let out_vals: Vec<f32> = {
        let data = readback_buf.slice(..).get_mapped_range();
        bytemuck::cast_slice(&data).to_vec()
    };
    readback_buf.unmap();

    let mut gpu_ns: Option<u128> = None;
    if let Some(trb) = ts_read_buf.as_ref() {
        let (ttx, trx) = std::sync::mpsc::channel();
        trb.slice(..).map_async(wgpu::MapMode::Read, move |r| {
            let _ = ttx.send(r);
        });
        device.poll(wgpu::Maintain::Wait);
        if trx.recv().unwrap().is_ok() {
            let ticks: [u64; 2] = {
                let data = trb.slice(..).get_mapped_range();
                *bytemuck::from_bytes(&data)
            };
            trb.unmap();
            if can_write_ts && ticks[1] > ticks[0] {
                let period = queue.get_timestamp_period() as f64;
                gpu_ns = Some(((ticks[1] - ticks[0]) as f64 * period) as u128);
            }
        }
    }

    let effective_ns = gpu_ns.unwrap_or(host_elapsed_ns);
    let slack_ns = TROPICAL_P95_CAP_NS as i128 - effective_ns as i128;
    println!(
        "adapter={} supports_ts={} can_write_ts={} gpu_ns={:?} host_ns={} tropical_slack_ns={} out_ep={:?}",
        info.name, supports_ts, can_write_ts, gpu_ns, host_elapsed_ns, slack_ns, out_vals
    );
}
