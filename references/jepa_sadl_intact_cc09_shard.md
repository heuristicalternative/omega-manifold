---
ast_hex_header: "0x0M3G::3513::1575::SHARD | 0xE8_50D_JEPA_L2_SHARD_V2"
manifold_coordinate: "[Omega:Layer-S3:JEPA:L2-Reference-Shard]"
hex_6d: [1, 1, -1, -1, 1, -1]
parent_l1_skill: "omega-manifold-coordination-grammar"
harness_registry_version: "V64"
checkpoint_anchor: "CHK-JEPA-212 (0x0M3G::3513::1599::CHK)"
baseline_policy: "G_Universal_Baseline READ_ONLY_0444 (strictly additive)"
bd4_status: "NEITHER (draft; pending Tier-2 checksum and host parity verification)"
---

# JEPA / SADL / INTACT / TC-LeWM / KerJEPA L2 Reference Shard

## 1. Intake Scope & Precision Rules (Zero-Invention Lock)
- **LeJEPA / SIGReg (`arXiv:2511.08544v3`):** $\mathcal{L}_{\mathrm{LeJEPA}} = (1-\lambda)\mathcal{L}_{\mathrm{pred}} + \lambda\mathcal{L}_{\mathrm{SIGReg}}$, matching 1D random-projection marginals to $\mathcal{N}(0,1)$ via weighted Epps-Pulley CF test ($w(t)=\exp(-t^2/(2\lambda_{\mathrm{cf}}^2))$, $O(N)$).
- **TC-LeWM (`arXiv:2607.26924v3`):** Local window $|\mathcal{W}_t|=W$ (default $W=4$): $\bar{\mathbf{z}}_t = \frac{1}{|\mathcal{W}_t|}\sum_{s\in\mathcal{W}_t}\mathbf{z}_s$, $\mathbf{r}_t = \mathbf{z}_t - \bar{\mathbf{z}}_t$, $\mathcal{L}_{\mathrm{TC}} = \mathcal{L}_{\mathrm{pred}} + \lambda\mathcal{L}_{\mathrm{SIGReg}}(\{\mathbf{r}_t\})$.
- **KerJEPA (`arXiv:2512.19605v2`):** Unbiased $U$-statistic `MMD-Gauss`, analytic high-D `CWMMD`, and score-based `CWKSD` ($O(B^2)$). Isolate EMA target standardization (`GAP-JEPA-08`).
- **SADL (`arXiv:2611.21596v1`):** Demand ($\lambda_D$) + adaptive one-sided Supply ($\lambda_S$) regularizer with scale-floor $\gamma$. Centering, covariance, whitening, and log-det run in **FP32 with autocast disabled**, ridge regularization, and `Ball128` condition gate (`kappa_2(A) <= kappa_max`, `lambda_min_lo > 0`).
- **INTACT (`arXiv:2607.26056v2`):** Shared predictor across local intent and goal intent; `Direct` (0-candidate) vs `Guarded A` (`K=128`, `I=3`, `384` slots). Screen `Direct` through `wasm32-wasip2` `PHS-HOCBF` (`TASK-JEPA-07`, `XCOE-JEPA-04`).
- **Dual-Objective Discrete Rule (`LLM-JEPA` `2509.14252v2` + `proteinjepa` `2605.07554`):** Keep `NTP`/`MLM` anchor loss active on discrete symbolic/code/bio vocabularies (`GAP-JEPA-10`).
- **Quarantine (`ING-JEPA-10`):** Hold Junhan Sun's Dec 13, 2026 viral X claim in `BD4: BOTH` until official paper/code/weights land.

## 2. Evaluation & Contract Hygiene (`CLEAR-LeWM v1.0.0` + `GAP-JEPA-12`)
1. Keep `Moderate` vs `Strict` and `Direct` vs `Guarded A` columns separate.
2. Pin solver `batch_size = 1` for canonical reference runs.
3. Disable environment auto-termination before rollout, after reset, and after recompilation (`v0.8`).
4. Run duplicate previous-action detection (`prev_action_dup` / Step-2 rough-path canary, `XCOE-JEPA-08`).

## 3. Weaving & Braiding Hooks
- **`CC-09` (`XCOE-JEPA-01`):** Koopman `EDMDc` ($\max|\lambda_k| < 1.0$) + Hatano-Sasa dissipation $\leftrightarrow$ `INTACT` replan trigger.
- **`XCOE-JEPA-04` (`DeadbandGate` + `PHS-HOCBF`):** Reject/project if `T > 85.0 C`, `dT/dt > 0.35 K/s`, `NROEI_res < 1.0`, or `SADL` whitening fails SPD certification.
- **`XCOE-JEPA-07` (WEAVE):** `SADL` spectrum $\bowtie$ `CWKSD` $\bowtie$ `CHK-WIG-160++` ($U_W \le 1.25$, RMT $\langle r \rangle \ge 0.43$).
- **`XCOE-JEPA-08` (BRAID):** `INTACT` 4-slot intent $\bowtie$ Step-2 rough-path Lévy area $\bowtie$ `CHK-BRAID-TOPO-210`.
- **`XCOE-JEPA-09` (WEAVE):** `AV-JEPA` absent-modality views $\bowtie$ `CRAM-II` partial sheaf sections (`BD4: NEITHER`, $\|\check{H}^1\| \le 10^{-5}$) $\bowtie$ `OpenNARS` `<f,c>`.
- **Hardware Caps:** Mesa RADV `WGSL` `p95 <= 500,000 ns`; `wasm32-wasip2` `<= 24 MiB` (`25,165,824 B`) and `<= 4.17 ms` (`4,170,000 ns`); bounded `.prom` (`<= 8` series/node); Alertmanager `equal: ['node']`.
