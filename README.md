# Thor-Studio

**[下载正式发行 / Download Tela 0.6.3 R6](https://github.com/tobecsw/Thor-Tela/releases/tag/v0.6.3-r6)** ? [ARM64 SM110a package](https://github.com/tobecsw/Thor-Tela/releases/download/v0.6.3-r6/Thor-Tela-v0.6.3-linux-aarch64-sm110a.tar.gz) ? [安装指南 / Setup](https://github.com/tobecsw/Thor-Foundation/blob/main/GETTING-STARTED.md) ? [源码构建 / Source build](https://github.com/tobecsw/Thor-Tela/blob/main/ELASTIC-RESIDENCY.md). [Exact paired adapter source](https://github.com/tobecsw/Thor-Studio/tree/70a803d4658724a6fcd812c9565befde98189a31).


**2027-01-02 最新配套 / Latest paired validation:** Studio 0.5.9 with locally qualified Tela 0.6.4 R4, native video and still workflows; fresh-prompt warm **53.124 s**. [Source](https://github.com/tobecsw/Thor-Tela/tree/main/tela/stacks/v0.6.4-r4) · [Benchmark](https://github.com/tobecsw/Thor-Tela/blob/main/BENCHMARK.md#tela-064-r4). The signed public 0.6.3 pair remains available for prebuilt installation and rollback.

**Published pairing:** [Tela 0.6.3 R6](https://github.com/tobecsw/Thor-Tela/releases/tag/v0.6.3-r6) ? [Studio 0.5.9 matched source](https://github.com/tobecsw/Thor-Studio/tree/70a803d4658724a6fcd812c9565befde98189a31) ? [historical Studio R6](https://github.com/tobecsw/Thor-Studio/releases/tag/v0.5.9-r6). 保留上游作者 Shawll (panxxpan) 与原生界面。


**运行库新实测 / Optional cuDNN 9.29 runtime (2026-12-31):** 在同一正式签名0.6.3引擎和45GiB池/40GiB逻辑预算下，768×448 / 124f / 8步 / 立体声新提示词热成片 **53.600 s**，本机正式loader已验；保留9.20兼容安装与回退。 / Qualified on the tested board, with the original 9.20 reference and rollback retained. [性能与兼容选择 / Measurements and runtime option](https://github.com/tobecsw/Thor-Tela/blob/main/BENCHMARK.md#optional-cudnn-929-runtime--可选-cudnn-929-运行库).

**官方 AWQ 新里程碑 / Official NVFP4 AWQ verified (2026-12-31):** 原生55.270秒热成片（768×448/124f/8步/立体声），主DiT与文本各50层常驻。/ 55.270 s warm video, full dual 50-layer residency. [性能基线 / Benchmark](https://github.com/tobecsw/Thor-Tela/blob/main/BENCHMARK.md#official-nvfp4-awq--%E5%AE%98%E6%96%B9-awq-%E5%AE%9E%E6%9C%BA%E9%AA%8C%E6%94%B6) · [官方下载 / Model sources](https://github.com/tobecsw/Thor-Foundation/blob/main/GETTING-STARTED.md#%E6%8E%A8%E8%8D%90%E6%9D%83%E9%87%8D--recommended-model-assets).

**0.6.3 历史 AWQ + cuDNN 9.29 实测 / Historical 0.6.3 AWQ + cuDNN 9.29 (2026-12-31):** 同规格新提示词热成片 **53.589 s**，主DiT与官方AWQ文本各50层常驻（768×448/124f/8步/立体声）。/ Verified warm generation with dual 50-layer residency. [实测与冷却口径 / Benchmark and cooling protocol](https://github.com/tobecsw/Thor-Tela/blob/main/BENCHMARK.md#official-awq-cudnn-929).

## 版本演进 / Version evolution

| 日期 / Date | 版本 / Version or source | 主要进展 / Highlights |
|---|---|---|
| 2027-01-02 | [Tela 0.6.4 R4](https://github.com/tobecsw/Thor-Tela/tree/main/tela/stacks/v0.6.4-r4) | Paired native engine qualification; video and 1024x1024 two-step still acceptance · [Benchmark](https://github.com/tobecsw/Thor-Tela/blob/main/BENCHMARK.md#tela-064-r4) |
| 2026-12-31 | [Official AWQ + cuDNN 9.29](https://github.com/tobecsw/Thor-Tela/blob/main/BENCHMARK.md#official-awq-cudnn-929) | 双常驻直连验收 / Dual-resident model qualification · **53.589 s warm**；应用运行保护85℃（启动75℃不变） / 85°C application runtime guard |
| 2026-12-31 | [合法配置连拍切换 / Managed profile transitions](studio/native-residency/README.md#managed-startup-profile-transitions--合法配置连拍切换-2026-12-31) | 精确startup变化经原安全释放后直接启动native，后续同配置常驻；CPU与实机部署验收 / Reusable qualified native transition |
| 2026-12-31 | [连续出片控制层优化 / Continuous queue](studio/native-residency/README.md#continuous-video-queue-completion--连续出片终态优化-2026-12-31) | 视频终态轮询 1 s→250 ms，保留原生批量与兼容配置热复用；CPU验证/实机切换通过 / Faster completion detection with validated lifecycle |
| 2026-12-31 | [cuDNN 9.29 runtime qualification](https://github.com/tobecsw/Thor-Tela/blob/main/BENCHMARK.md#optional-cudnn-929-runtime--可选-cudnn-929-运行库) | 可逆运行库实机验收 / Reversible runtime qualification · 53.600 s warm |
| 2026-12-31 | [Tela 0.6.3 R6 signed release](https://github.com/tobecsw/Thor-Tela/releases/tag/v0.6.3-r6) | 正式签名发行、预编译 SM110a、配套更新与回退 / Signed prebuilt engine and paired update/rollback |
| 2026-12-31 | [官方AWQ验收 / Official AWQ](https://github.com/tobecsw/Thor-Tela/blob/main/BENCHMARK.md#official-nvfp4-awq--%E5%AE%98%E6%96%B9-awq-%E5%AE%9E%E6%9C%BA%E9%AA%8C%E6%94%B6) | 独立原生配套资格 / Isolated native profile qualification · 55.270 s warm |
| 2026-12-31 | [Elastic layer option](studio/native-residency/README.md) | 双50层常驻配套、连续生图 / Dual residency and stills · [本次实测 / Measured](https://github.com/tobecsw/Thor-Tela/blob/main/BENCHMARK.md) |
| 2026-12-31 | [Single-pass profile](https://github.com/tobecsw/Thor-Studio/commit/ce10bb9d6edbc42dcd6b4c7a0b341357dfce880c) | 常驻与默认单采、按需超分 / Single pass and optional upscaling |
| 2026-12-31 | [Native Serve](https://github.com/tobecsw/Thor-Studio/commit/4fb84bd7dc185010b88d537c962d89009da5b5a6) | 跨任务主DiT常驻 / Managed DiT residency |
| 2026-12-31 | [0.5.9 R6](https://github.com/tobecsw/Thor-Studio/releases/tag/v0.5.9-r6) | AI视觉提示及硬件监控 / Vision and telemetry · 视觉帮写17项检查、实机11.606 s（非成片） / vision writing checks and latency |
| 2026-12-30 | [0.5.9 R5/R4/R3](https://github.com/tobecsw/Thor-Studio/releases/tag/v0.5.9-r5) | 原生就绪、轻预览、签名配套 / Readiness and paired upgrade |
| 2026-12-18 | [Signed manual update](https://github.com/tobecsw/Thor-Studio/commit/e202c9045c33dfd815dcfb52bc2b408880ec3309) | 签名升级与回退 / Signed upgrade and rollback |
| 2026-12-13 | [v0.1.0](https://github.com/tobecsw/Thor-Studio/releases/tag/v0.1.0) | 原生界面及7/7回归 / Native UI and regression |


维护记录格式 / Update-record format: 日期 · 版本或提交链接 · 修改内容 · 实测性能（仅有实测时，链接唯一基线）。 / Date · version/commit · changes · measured performance when available (link the single benchmark).

**极简维护 · 能力解锁 · 性能调优**
**Minimal Maintenance · Capability Unlocking · Performance Tuning**

[中文](#中文) | [English](#english) | [Thor-H3 总入口 / Project hub](https://github.com/tobecsw/Thor-H3) | [v0.1.0 Release / 发布说明](RELEASE.md)

## 先看这里 / Start here

**日常快速生成 / Recommended daily workflow:** 默认单次采样，不开超分、不启用二次采样；有确切输出分辨率或细节需求时按需开启对应功能。 For everyday fast generation, use a single sampling pass by default, with pixel upscaling and second-pass sampling disabled; enable either only when needed. This is a workflow recommendation, not a change to existing installation settings.

第三层：用户使用界面。复用 panxxpan/Tela-H3-Studio 的原生导演台、工作流及更新机制，通过外置桥接调用 Thor-Tela，不重新开发推理引擎。

Layer 3 — user interface. Reuses panxxpan/Tela-H3-Studio's native director UI, workflows and updater, connecting to Thor-Tela via an external bridge rather than building another inference engine.

**历史 v0.1.0 回归 / Historical verified results:** 7/7 测试；实机隔离生成通过；0.4.11→0.4.12 原生更新、主动回退及故障自动回退通过，30个原始程序文件精确恢复。不是所有工作流均已验证。

7/7 tests; isolated rendering passed; native update 0.4.11→0.4.12, explicit and automatic failure rollback passed with 30 original program files restored exactly. Not all workflows were tested.

**完整搭配 / Full stack:** [Thor-Foundation](https://github.com/tobecsw/Thor-Foundation) → [Thor-Tela](https://github.com/tobecsw/Thor-Tela) → [Thor-Studio](https://github.com/tobecsw/Thor-Studio)。底座 → 引擎 → 网页应用；foundation → inference → web UI. Foundation 可独立使用，Tela 不依赖 Studio；要完整网页生成，三个仓库都需要。 Foundation works independently; Tela needs no Studio; the complete web stack uses all three.

**[完整复现教程 / Complete setup guide](https://github.com/tobecsw/Thor-Foundation/blob/main/GETTING-STARTED.md)** — 从克隆、环境预检、编译到网页启动。 Clone, preflight, build, launch and verify. 需另行准备兼容 Linux、官方运行库和模型资产，不是一键整机安装包。 Compatible Linux, vendor runtime and model assets are separate prerequisites.

## 中文

面向 [Tela-H3-Studio 原版](https://github.com/panxxpan/Tela-H3-Studio) 的外置应用适配。复用官方导演台、工作流与更新机制，通过 Thor-Tela 独立引擎入口与 Foundation 资源接口运行；不重复开发原生功能，不直接管理 CUDA 算子。

- `studio/adapter/thor_studio/`：外置 hooks、JS 功能、监督进程和原生更新接入。
- `studio/thor_launch.py`：读取 Studio 选定的模型和 spill 路径，调用独立 Tela launcher。
- `studio/deploy_studio.py`：指定 Foundation、Tela launcher 与运行路径，使用 `--serve` 启动官方 Studio。

官方程序单独获取并使用非特权服务账号运行。原生更新失败时验证并恢复原程序；共享依赖变更需要独立验收，不静默修改公共环境。已验证 0.4.11→0.4.12 原生更新、主动回退和失败自动回退。

## English

External application adaptation for [official Tela-H3-Studio](https://github.com/panxxpan/Tela-H3-Studio). Reuse the upstream director interface, workflows and native updater through the independent Thor-Tela launcher and Foundation resource interface. Do not duplicate upstream features or manage CUDA kernels in Studio.

- `studio/adapter/thor_studio/`: external hooks, JS extensions, supervisor and native update integration.
- `studio/thor_launch.py`: maps the selected model/spill paths to the independent Tela launcher.
- `studio/deploy_studio.py`: explicit Foundation/Tela launcher paths and runtime arguments; use `--serve` to launch official Studio.

Acquire the official release separately and run as the intended unprivileged service account. Failed updates restore the previous verified program. Shared dependency changes require independent validation, not silent changes to the common runtime. Native upgrade 0.4.11 to 0.4.12, explicit rollback and automatic failed-health rollback were verified.

## 安装示例 / Installation example

`python studio/deploy_studio.py --foundation ../Thor-Foundation --tela-launcher ../Thor-Tela/runtime/engine_launch.py --studio <official-release-dir> --runtime <shared-runtime> --engine <tela-binary> --models <model-library> --ffprobe <ffprobe> --gpu-lock <gpu-lock> --pipeline-lock <pipeline-lock> --state <state-dir> --output <output-dir> --staging <output-dir>/.thor-staging --spill <spill-dir> --cache <cache-dir> --port 18902 --serve`

所有任务使用相同资源协调路径；模型和厂商依赖单独合法获取。
All generation tasks must use the same resource coordination paths. Acquire models and vendor dependencies separately from authorized sources.

## 许可 / Licensing

保留 [上游 Studio 许可](studio/LICENSE) 和修改声明；自主代码公开许可尚未选定。
Preserve the [upstream Studio license](studio/LICENSE) and modification notices. The public license for independently authored code is not yet selected. See [NOTICE](NOTICE.md).

### R4 opt-in local LLM endpoint

The official Studio 0.5.9 source remains unchanged. A deployment operator may explicitly set THOR_X99_LLM_BASE to a single trusted RFC1918 IPv4 HTTP endpoint on port 8080 with path /v1. Default: empty (disabled). No private address is bundled. Only that canonical endpoint supports empty credentials; no proxy or redirect, no credential forwarding, explicit model requests use resident-only and the hidden local-resident alias avoids switching. Text-only, unknown or non-resident models reject image content; verified resident vision models can accept bounded inline JPEG/PNG/WebP references. For each vision call, the hidden alias is resolved to the currently verified X99 resident canonical model and the existing resident-only header binds the call; switching, fallback and unsafe content are refused. External providers retain their original authentication and transport. This does not auto-load weights or change user selection.

### Resident vision prompt-writing fix (source-only, 2026-12-31)

Studio's native video AI prompt-writing sends reference images. The previous text-only adapter guard refused every image even when the resident backend had verified vision support. The external adapter now validates inline images (2 MiB each, 12 MiB total, at most 11 still references, max 16M pixels and 8192-pixel side), requires matching health/status/registry evidence, and binds the request to the currently resident canonical model with the gateway's existing resident-only header. No automatic loading, model switch, text-only fallback, credential forwarding, proxy, external URLs or redirects. Settings, native Studio source, released tags and engine binaries are unchanged. 17 isolated checks and one actual synthetic I2VA AI-writing call (HTTP 200, valid H3 format, 11.606s, one local invocation, no video rendering) passed on the maintained board; actual end-to-end verification used one supported resident model, not every model or another physical board. Existing installations should update only matching external adapter + manifest via their established manual maintenance path; retain the prior exact pair.

### R6 source-only external adapter: THOR hardware monitoring (2026-12-31)

THOR unified DRAM does not provide independent VRAM. The native Studio strip's generic NVIDIA-SMI path was unavailable and its RAM calculation counted the preallocated hugepage pool as used host RAM. On identified Tegra264 and exact supported Studio 0.5.9 assets only, the external adapter displays GR3D activation and thermal-zone temperature, CPU /proc/stat delta, allocated huge pages / reserved pool, and ordinary host RAM excluding that pool. Explicitly label GPU Pool versus Host RAM; shared total/available and reserved pages are in tooltips. Unknown/missing sensor data stays unknown; frequency is not GPU utilization, and no unverified power is shown. A bounded local tegrastats sample is cached for 2 seconds; does not invoke Doctor, CUDA, inference or render, and never alters engine budgets, configuration, or native Studio files. Actual idle maintained board: 58.7 GiB shared DRAM, pool 0/45 GiB, host RAM 8.153/13.7 GiB, GPU 0%/37.56°C, CPU 1.0%; three near-synchronous comparisons with procfs/sysfs matched, cache freshness verified. 21 Python and 19 JS assertions passed, actual native ES module syntax verified. Preserves resident vision AI-writing adapter and current engine/manual rollback. Busy and missing sensors tested in fixtures; real load/other board not claimed. Upgrade matching external source/manifest together; keep previous source pair. No new engine binary or asset, original author/license unchanged.

## External guard diagnostics and current attempt (source-only maintenance)

Native Studio 0.5.9 used the latest `tela:` line to summarize child failure, so a single-pass warning could mask a later THOR resource-guard exit. On verified Tegra264 and exact upstream runtime/media-gallery source, the external hook tracks only the final `Thor guard:` line from the same actual child invocation immediately preceding an exit 3; it preserves original logs, other native errors and cancel behavior. No historical-log scan, prompt, filenames, or cross-task attribution. Current render labels use the structured actual Tela CLI size/frame/step flags without projecting prompt data; completed/failed/canceled attempts are separate from last successful fingerprint, and after restart a native requested history entry is explicitly labeled requested, or unknown if no dimensions were stored. 26 isolated assertions passed; actual installed API and subsequent natural current render were read-only verified against prior successful history. No extra generation was started to test this UI. Preserves R6 resident-vision and shared-memory monitoring patches. Related portable [all-size host planner source](https://github.com/tobecsw/Thor-Tela/commit/4bb48bb84f7f46fc6753347824f32f4fdfea6fe5), separately qualified local 0.6.3 signed engine and complete local launcher are not published. The old public engine channel and tags remain unchanged; source-only update does not grant new public engine compatibility. Existing deployment: use matching external files and manifest together, retain the previous exact configuration for rollback.


## Optional native Serve continuous residency (source-only)

The [native residency external adapter](studio/native-residency/README.md) records the guarded local Tela 0.6.3 acceptance, exact reference mapping, original CLI fallback (including chained upscalers), explicit Pico/Media drain, and source-only installation boundaries. It includes portable source and synthetic CPU/HTTP tests; the [public signed R6 engine](https://github.com/tobecsw/Thor-Tela/releases/tag/v0.6.3-r6) is available separately; model files and root-owned profiles use the installation guide.

### Minimal upstream latent-upscale mapping (source-only)

The existing external native Serve adapter now maps eligible upstream latent-upscale options losslessly, including split/refine/upscale-only, and verifies output geometry independently. The original upstream pixel stage remains separate and may unload the main model. No engine code or binary upgrade is included. See the [validation and fallback boundaries](studio/native-residency/README.md#upstream-latent-upscaling-external-mapping-no-engine-source-change). The existing tags/releases are unchanged.

Latest source-only stability update: [default single-pass native mapping and guarded recovery](studio/native-residency/README.md#default-single-pass-native-mapping-and-guarded-recovery-source-only). No new engine binary or release tag.
