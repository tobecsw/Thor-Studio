# Thor-Studio v0.1.0

**极简维护 · 能力解锁 · 性能调优**
**Minimal Maintenance · Capability Unlocking · Performance Tuning**

## 中文

首个私人源码发布版本。基于已归档 NAS 基线，仅纳入符合上游复用及极简维护方向的已验收增量。复用原生升级，删除重复更新工具；健康检查、主动回退与失败自动回退已验证。

| 验收项 | 结果 |
|---|---|
| 三仓库干净克隆测试 | 24/24 通过 |
| Tela 全量编译与链接 | 通过，780.66 秒 |
| 768×448、56帧、带音频生成 | 原引擎 46.11 秒；新引擎 46.08 秒；输出 SHA256 一致 |
| 峰值显存 | 均为 23302 MiB |
| Studio 原生更新 | 0.4.11 → 0.4.12；主动及失败自动回退通过 |

现役系统不切换；版本标签用于复现，不限制未来更新。仅在现有 Thor-U 实机验收；未覆盖全部工作流、其他物理设备、能耗或完整恢复演练。FP4 注意力等后续能力不作为首版条件。不分发权重、厂商二进制或私人配置。保留上游许可与署名；自主代码公开许可待定。

## English

First private source release, based on the archived NAS baseline with validated changes that simplify maintenance and maximize upstream reuse. Reuse the native updater and remove duplicate update tooling; health checks, explicit rollback and automatic failure rollback verified.

| Validation | Result |
|---|---|
| Clean-clone tests across three repositories | 24/24 passed |
| Full Tela build and linkage | Passed, 780.66 s |
| 768×448, 56-frame render with audio | Original 46.11 s; candidate 46.08 s; identical output SHA256 |
| Peak GPU allocation | 23302 MiB for both |
| Native Studio update | 0.4.11 → 0.4.12; explicit and automatic failure rollback passed |

No production switch. Release tags support reproducibility without locking future updates. Validated on the existing Thor-U only; not all workflows, other physical boards, energy consumption or full recovery drills were tested. Future capabilities such as FP4 attention are not release prerequisites. No model weights, vendor binaries or private configurations are distributed. Retain upstream licenses and attribution; the public license for independent code remains undecided.

## R4 / 2026-12-30

- Upstream Tela v0.6.2 b714e2419016; 18-file external SM110a adaptation, pinned full source tree and exact signed package. Official Studio remains v0.5.9; Foundation remains v0.1.0.
- Actual full build and portable ABI5; real synthetic 56-frame 768×448 INT8/audio with decoded audio and video exactly equal to prior R3; all 50 DiT layers resident, zero streamed blocks, graph on, peak22.902GiB, minimum ordinary RAM2507MiB, maximum60.5°C. Native44.02s, final completion sample46.48s; this single test demonstrates compatibility, not improved speed or larger arbitrary workloads. Dedicated-ledger diagnostic text was not observed; exact compiled macro and launcher hash gate retained.
- Production native manual signed update 0.6.1→0.6.2, exact prior R3 rollback pointer, original configuration retained. Fresh isolated signed installation without GPU and old R3 launcher rejection passed. No autonomous model switching or auto-upgrade. Seppia vendored BSL license retained.
- Opt-in exact private X99 endpoint (THOR_X99_LLM_BASE defaults empty); no credential forwarding, resident-only routing, no redirect/proxy, text-only guard. Actual device model enumeration plus isolated public adapter protocol checks passed, no real LLM inference.

## R5 external adapter / 2026-12-30

Official Studio 0.5.9 source and author/free-use notice unchanged; R5 is the independent external bridge. Pair the exact [Tela R5 launcher source](https://github.com/tobecsw/Thor-Tela/releases/tag/adapter-v0.6.2-r5) with the unchanged [signed Tela R4 engine](https://github.com/tobecsw/Thor-Tela/releases/tag/v0.6.2-r4). Update launcher and adapter together manually; existing local configuration, old API/paths, model files and outputs are preserved. Do not overwrite a customized deployment; use its prior paired adapter/launcher and signed R3/R4 rollback mechanism if a check fails.

- Old flat preset preflight reuses original slot conversion and exact present compatible filenames; reject actual missing/broken/malformed or unqualified files. The local non-AWQ text ID retains backward compatibility; official INT4/INT8 remain catalog candidates for a blank install (fresh config chooses auto). Official NVFP4 AWQ has its own identity and cached/not-activated / not-qualified state on SM110a. A user-supplied compatible non-AWQ encoder is recognized only through actual filename, header/layout and native doctor, never a public default or a download source. No weight redistribution; independent official-text render acceptance remains pending.
- Passive high-resolution image preview uses a native bounded cached thumbnail, video completion shows a poster without implicit playback/full download. The original asset remains downloadable and loads only upon explicit action; failure never silently falls back to the full original. Native in-progress preview off only on fresh setup, existing preferences preserved. Cache misses are bounded/serialized/idle-only and reject resource pressure. No output quality change.
- Native Thor driver detection requires exact SM110a doctor healthy and actual runtime/codec readiness; desktop false positive corrected without suppressing real failures. Original X99 opt-in endpoint behavior and authorization retained, empty by default. Pure runtime adapter, no official source changes.
- Local integrated parser/registry 15 checks, native environment 13 checks, isolated preview acceptance and actual native HTTP evidence. Public adapted source passes static/isolated fixtures; no independent fresh physical board or R5 GPU render. Prior local 104.4s synthetic video completed, but 75°C test was **not passed**, see validation and R5 launcher release. Do not claim all workloads or higher throughput.

## 2026-12-31 — resident vision AI-writing source maintenance

Source-only external adapter guard update; existing release tags and engine binaries unchanged. Verified resident vision can handle bounded inline references; unknown, unsupported, busy or non-resident states fail closed, and images never trigger automatic model switching or cross-device fallback. 17 isolated checks and one synthetic native video I2VA prompt-writing call passed (HTTP 200, H3 validation true, one local request, 11.606s). No original prompt, user image, private endpoint, weights or binary included. See README for deployment and scope.

### R6 source-only external adapter: THOR hardware monitoring (2026-12-31)

THOR unified DRAM does not provide independent VRAM. The native Studio strip's generic NVIDIA-SMI path was unavailable and its RAM calculation counted the preallocated hugepage pool as used host RAM. On identified Tegra264 and exact supported Studio 0.5.9 assets only, the external adapter displays GR3D activation and thermal-zone temperature, CPU /proc/stat delta, allocated huge pages / reserved pool, and ordinary host RAM excluding that pool. Explicitly label GPU Pool versus Host RAM; shared total/available and reserved pages are in tooltips. Unknown/missing sensor data stays unknown; frequency is not GPU utilization, and no unverified power is shown. A bounded local tegrastats sample is cached for 2 seconds; does not invoke Doctor, CUDA, inference or render, and never alters engine budgets, configuration, or native Studio files. Actual idle maintained board: 58.7 GiB shared DRAM, pool 0/45 GiB, host RAM 8.153/13.7 GiB, GPU 0%/37.56°C, CPU 1.0%; three near-synchronous comparisons with procfs/sysfs matched, cache freshness verified. 21 Python and 19 JS assertions passed, actual native ES module syntax verified. Preserves resident vision AI-writing adapter and current engine/manual rollback. Busy and missing sensors tested in fixtures; real load/other board not claimed. Upgrade matching external source/manifest together; keep previous source pair. No new engine binary or asset, original author/license unchanged.

## External guard diagnostics and current attempt (source-only maintenance)

Native Studio 0.5.9 used the latest `tela:` line to summarize child failure, so a single-pass warning could mask a later THOR resource-guard exit. On verified Tegra264 and exact upstream runtime/media-gallery source, the external hook tracks only the final `Thor guard:` line from the same actual child invocation immediately preceding an exit 3; it preserves original logs, other native errors and cancel behavior. No historical-log scan, prompt, filenames, or cross-task attribution. Current render labels use the structured actual Tela CLI size/frame/step flags without projecting prompt data; completed/failed/canceled attempts are separate from last successful fingerprint, and after restart a native requested history entry is explicitly labeled requested, or unknown if no dimensions were stored. 26 isolated assertions passed; actual installed API and subsequent natural current render were read-only verified against prior successful history. No extra generation was started to test this UI. Preserves R6 resident-vision and shared-memory monitoring patches. Related portable [all-size host planner source](https://github.com/tobecsw/Thor-Tela/commit/4bb48bb84f7f46fc6753347824f32f4fdfea6fe5), separately qualified local 0.6.3 signed engine and complete local launcher are not published. The old public engine channel and tags remain unchanged; source-only update does not grant new public engine compatibility. Existing deployment: use matching external files and manifest together, retain the previous exact configuration for rollback.


## Optional native Serve continuous residency (source-only)

The [native residency external adapter](studio/native-residency/README.md) records the guarded local Tela 0.6.3 acceptance, exact reference mapping, original CLI fallback (including chained upscalers), explicit Pico/Media drain, and source-only installation boundaries. It includes portable source and synthetic CPU/HTTP tests; the private qualified engine, weights, credentials, and machine profile are not distributed. Existing public engine releases remain unchanged.

### Minimal upstream latent-upscale mapping (source-only)

The existing external native Serve adapter now maps eligible upstream latent-upscale options losslessly, including split/refine/upscale-only, and verifies output geometry independently. The original upstream pixel stage remains separate and may unload the main model. No engine code or binary upgrade is included. See the [validation and fallback boundaries](studio/native-residency/README.md#upstream-latent-upscaling-external-mapping-no-engine-source-change). The existing tags/releases are unchanged.

**日常快速生成 / Recommended daily workflow:** 默认单次采样，不开超分、不启用二次采样；有确切输出分辨率或细节需求时按需开启对应功能。 For everyday fast generation, use a single sampling pass by default, with pixel upscaling and second-pass sampling disabled; enable either only when needed. This is a workflow recommendation, not a change to existing installation settings.


### Default single-pass native mapping and guarded recovery (source-only)

The exact native startup `cuda-graph=auto` and `qkv-chunk=auto` are preserved. Only a CLI spill path already validated against the original managed path is omitted from the HTTP request; the native process uses its existing private session spill. Arbitrary paths remain denied. An original CLI fallback now uses a private per-render spill lease and reclaims only its own reproducible native temporary shards after process-group exit and full-page release; unknown or unproved entries are retained and block admission. No engine source or binary change.

The local application runtime thermal limit is 80 °C; initial admission and manual Pico/Media switching remain below 75 °C. Required CPU/GPU/TJ sensors, invalid/missing readings, the original 45 GiB pool, 2500 MiB ordinary RAM guard, reserved-page, swap, disk and dual-lock protections remain fail-closed; the OS/firmware hardware protection is unchanged. Thermal failures record raw milli-Celsius readings or read/missing errors and sample timestamps. Do not infer the trip temperature from a later cached dashboard GPU-only value. An isolated 480×832/124-frame single-pass 8-step synthetic request admitted the exact native auto profile, reached 50/50 main weights and captured the native graph, but correctly stopped at GPU/TJ 77.125 °C under the earlier 75 °C runtime limit; no artifact was claimed. This measurement is not a guarantee that arbitrary longer workloads will remain below 80 °C. Portable CPU/HTTP fixtures: 171 checks, including exact auto/knots/window mapping, 75 °C admission versus 80 °C runtime, missing sensors and owned-spill recovery. Existing engine releases and tags remain unchanged.
