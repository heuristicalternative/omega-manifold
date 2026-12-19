// AST-Hex Header: 0x0M3G::3513::1549::TASK | 0xE8_50D_JEPA_WGSL_LDS33_V1
// Target: Mesa RADV / AMD RDNA 32-bank LDS (stride=33)

struct Params {
    n_samples: u32,
    dim: u32,
    n_slices: u32,
    n_knots: u32,
    t_max: f32,
    gauss_lam: f32,
    _pad0: u32,
    _pad1: u32,
};

@group(0) @binding(0) var<uniform> params: Params;
@group(0) @binding(1) var<storage, read> residuals: array<f32>;
@group(0) @binding(2) var<storage, read> slices: array<f32>;
@group(0) @binding(3) var<storage, read_write> out_ep: array<f32>;

var<workgroup> lds_re: array<f32, 64 * 33>;
var<workgroup> lds_im: array<f32, 64 * 33>;

@compute @workgroup_size(64, 1, 1)
fn main(
    @builtin(local_invocation_id) lid: vec3<u32>,
    @builtin(workgroup_id) wid: vec3<u32>,
) {
    let s = wid.x;
    if (s >= params.n_slices) { return; }
    let tid = lid.x;
    let k_count = min(params.n_knots, 32u);

    for (var k = 0u; k < k_count; k = k + 1u) {
        lds_re[tid * 33u + k] = 0.0;
        lds_im[tid * 33u + k] = 0.0;
    }

    let dt = params.t_max / f32(max(k_count - 1u, 1u));
    for (var i = tid; i < params.n_samples; i = i + 64u) {
        var proj: f32 = 0.0;
        let x_base = i * params.dim;
        let s_base = s * params.dim;
        for (var j = 0u; j < params.dim; j = j + 1u) {
            proj = proj + residuals[x_base + j] * slices[s_base + j];
        }
        for (var k = 0u; k < k_count; k = k + 1u) {
            let tk = f32(k) * dt;
            let ang = proj * tk;
            lds_re[tid * 33u + k] = lds_re[tid * 33u + k] + cos(ang);
            lds_im[tid * 33u + k] = lds_im[tid * 33u + k] + sin(ang);
        }
    }
    workgroupBarrier();

    var stride = 32u;
    loop {
        if (stride == 0u) { break; }
        if (tid < stride) {
            for (var k = 0u; k < k_count; k = k + 1u) {
                lds_re[tid * 33u + k] = lds_re[tid * 33u + k] + lds_re[(tid + stride) * 33u + k];
                lds_im[tid * 33u + k] = lds_im[tid * 33u + k] + lds_im[(tid + stride) * 33u + k];
            }
        }
        workgroupBarrier();
        stride = stride >> 1u;
    }

    if (tid == 0u) {
        let inv_n = 1.0 / f32(max(params.n_samples, 1u));
        var t_ep: f32 = 0.0;
        for (var k = 0u; k < k_count; k = k + 1u) {
            let tk = f32(k) * dt;
            let trap = select(1.0, 0.5, k == 0u || k == (k_count - 1u));
            let phi_t = exp(-0.5 * tk * tk);
            let w_k = exp(-0.5 * (tk / params.gauss_lam) * (tk / params.gauss_lam)) * trap * dt;
            let re_hat = lds_re[k] * inv_n;
            let im_hat = lds_im[k] * inv_n;
            let err2 = (re_hat - phi_t) * (re_hat - phi_t) + im_hat * im_hat;
            t_ep = t_ep + err2 * w_k;
        }
        out_ep[s] = f32(params.n_samples) * t_ep;
    }
}
