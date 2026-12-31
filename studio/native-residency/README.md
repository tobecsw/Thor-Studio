# Optional native Serve residency (external Thor Studio adapter)

This external adapter implements the native Serve path for [signed Tela 0.6.3 R6](https://github.com/tobecsw/Thor-Tela/releases/tag/v0.6.3-r6) SM110a. Use the matching public launcher and explicit root-owned qualification profile. The source tree contains the integration and synthetic tests; download the signed engine separately.

**日常快速生成 / Recommended daily workflow:** 默认单次采样，不开超分、不启用二次采样；有确切输出分辨率或细节需求时按需开启对应功能。 For everyday fast generation, use a single sampling pass by default, with pixel upscaling and second-pass sampling disabled; enable either only when needed. This is a workflow recommendation, not a change to existing installation settings.

## What is preserved

- One native process can reuse its primary DiT across ordinary video requests with the same exact startup profile, including replacement/addition of ordered reference images. Model selection, sampler, step schedule, size, frame count, audio, CRF, pixel format, LoRA, and reference modifiers are passed losslessly for the admitted subset.
- Every request explicitly clears the startup/request LoRA family and applies its exact ordered LoRA list. The example tested transition is video -> still with no LoRA -> video with the original LoRA. Do not infer that all auxiliary codecs/text encoders remain GPU loaded.
- Unknown flags, unqualified models/quantization, unsupported modes, excessive references/body bytes, and pixel/latent upscalers are never silently removed. If a job is not exactly representable, the resident process is safely drained and the original CLI path remains authoritative. In particular, chained SeedVR2/RelayVSR pixel upscaling or TaoMate latent refinement may require main-model release and use the original CLI; this is expected, not a cache regression.
- Source-only native access is loopback with a per-session key, owner-only Unix IPC, peer UID and exact service identity, a fixed management action set, original shared GPU and pipeline locks, >=2500 MiB ordinary RAM guard, <75 C thermal guard, zero swap, and protected DATA/output volume reserves. The 32 MiB JSON cap is also dynamically limited by ordinary RAM; the actual serialized body is checked. This is a configured upper bound, not a claim that a full 32 MiB upload was GPU-tested.
- Uploaded references are typed structured data URIs; no arbitrary local path opening on the native HTTP server. Multipart upload cannot substitute for structured per-reference size/window/prompt-only modifiers. Video artifacts are copied through a bounded streaming GET, validated through the original launcher, then the native temporary artifact is deleted. If the result is uncertain after submission, there is no automatic replay. Synchronous stills retain a local active lease.
- Media mode only arms the next compatible request. Pico starts only after new Media admissions are closed, admitted work drains, the native process exits directly (no /free parking), and the full page pool returns. The reverse transition requires manually stopping Pico first. Existing authentication/CSRF and original Pico control guards are not replaced.

## Integration boundary

The files here are a portable configuration-isolated projection of the locally deployed external adapter. Install the Python modules into the trusted external adapter's module directory together; use the exact hook snippets from this directory only after auditing the existing launcher/route contracts. The original CLI validation, staging, media verification, lifecycle recording, and error reporting remain enabled. Set a root-owned qualification JSON (see example) and a root-owned systemd unit with only audited local environment keys. Never put a secret, private model identity, signed private release digest, or private machine path in this repository. Qualification requires the existing signed engine channel to recognize both the engine and the paired launcher. The example JSON intentionally contains non-qualifying placeholders.

A deployment must verify the final media output and original rollback independently, and must not run two GPU/pipeline owners. The included public CPU/HTTP tests use synthetic data and a fixture-only profile: `python3 -B test_mapper.py`, `python3 -B test_integration.py`, `python3 -B test_http.py`.

## Representative local hardware acceptance

One separately qualified signed Tela 0.6.3 SM110a installation, original 45 GiB pool and 2500 MiB/75 C guards, same 56-frame video quality eight-step profile:

| Stage | Output | Wall time | Native evidence |
|---|---|---:|---|
| 1 reference A | 480x832, 56 frames, stereo | 40.375 s | cold, 50/50, 19.6 GiB main weights |
| replace A by B, add C | 480x832, 56 frames, stereo | 34.225 s | same process/profile, no second ready banner, 0/50 streamed |
| still, explicit LoRA none | 1024x1024 PNG | 32.069 s | same process, 0/50 streamed |
| return to original video LoRA | 480x832, 56 frames, stereo | 47.227 s | same process, original LoRA logged, no second ready banner |

The first two stages held 22.91 GiB of the GPU pool; the still held about 23.34 GiB; the return video held 22.91 GiB. All four products were actually verified by the launcher. Direct graceful stop after queue/lease drain took 0.524 s with 23,040/23,040 two-MiB pages returned, no swap or leftover session spill. An independent sampling window after the first stage recorded minimum ordinary RAM 4005 MiB and maximum temperature 71.125 C; those are not falsely attributed to the full four-stage run. Initial integration attempts exposed artifact-download namespace collision and an isolated fixture lifecycle-boundary rejection; both were stopped without replay and corrected before the four-stage successful validation.

These are the hardware observations underlying the signed R6 release; preserve the tested profile and validate new combinations on the target. The older one-shot path, original guard targets, and the previous qualified rollback remain required.


### Upstream latent upscaling (external mapping, no engine source change)

The bridge accepts the existing native `latent-upscaler` render option for qualified model headers; it reuses Studio's upstream catalog header validator. Install with the original Studio catalog available on the module path. It preserves the original reference list/order, LoRA, seed, steps/knots and audio, and separately checks the exact native aligned output dimensions. The existing original path remains the fail-closed fallback for missing or unsupported assets/options, combinations that upstream cannot express, or a body/guard limit. Pixel RelayVSR/SeedVR2 remains the upstream staged CLI workflow, which may explicitly unload the main model; this is not a claim of simultaneous pixel-model residency. No kernel, allocator, new private protocol or engine binary changes.

On one THOR using its already-qualified Tela 0.6.3 build, five isolated native-Serve renders used one PID: 384x224/56f, split 6+2 with one reference -> 768x448 in 43.381 s; replacing/adding a second reference, same geometry/profile/steps, 29.238 s (different input; no new weight-ready banner; 50/50 layers, no streaming). Refine 20.214 s; upscale-only 30.250 s; 512x512 PNG 30.031 s; these are different recipes, not like-for-like quality benchmarks. Direct drain 0.525 s, full 45 GiB pool returned. An independent original Relay x2 stage from the synthetic output produced 1536x896/56f stereo in 9.032 s, then all pages returned. This is a hardware-specific integration result, not a guarantee for arbitrary dimensions/models. Existing quality settings and resource guards remain unchanged.

### Default single-pass native mapping and guarded recovery (source-only)

The exact native startup `cuda-graph=auto` and `qkv-chunk=auto` are preserved. Only a CLI spill path already validated against the original managed path is omitted from the HTTP request; the native process uses its existing private session spill. Arbitrary paths remain denied. An original CLI fallback now uses a private per-render spill lease and reclaims only its own reproducible native temporary shards after process-group exit and full-page release; unknown or unproved entries are retained and block admission. No engine source or binary change.

The tested local application's runtime thermal limit is now 85 °C (previously 80 °C); initial admission and manual Pico/Media switching remain below 75 °C. Required CPU/GPU/TJ sensors, invalid/missing readings, the original 45 GiB pool, 2500 MiB ordinary RAM guard, reserved-page, swap, disk and dual-lock protections remain fail-closed; the OS/firmware hardware protection is unchanged. Thermal failures record raw milli-Celsius readings or read/missing errors and sample timestamps. Do not infer the trip temperature from a later cached dashboard GPU-only value. An isolated 480×832/124-frame single-pass 8-step synthetic request admitted the exact native auto profile, reached 50/50 main weights and captured the native graph, but correctly stopped at GPU/TJ 77.125 °C under the earlier 75 °C runtime limit; no artifact was claimed. The qualified official AWQ + cuDNN 9.29 warm result of 53.589 s was obtained before the 85 °C change, under the original 80 °C guard, with a measured cooldown. An earlier warm attempt correctly stopped at 80.062 °C before artifact validation. A higher application limit is not a continuous OEM operating rating. Portable CPU/HTTP fixtures: 171 checks, including exact auto/knots/window mapping and the previously measured 75 °C admission versus 80 °C runtime, missing sensors and owned-spill recovery. Existing engine releases and tags remain unchanged.


### Optional elastic text weights (Tela 0.6.3)

The qualified native service can pass the audited `TELA_THOR_ELASTIC_TEXT_CACHE_MIB` setting to the original engine. Source default remains off. Install only a matching, independently qualified signed engine and launcher; set the root-owned service ceiling explicitly (2048 MiB conservative tested starting point, up to 16384 MiB on the validated hardware). Preserve startup, thermal, host RAM, disk, pool, and lock guards; use direct native drain before any engine/profile switch. [Replay and configuration](https://github.com/tobecsw/Thor-Tela/blob/main/ELASTIC-RESIDENCY.md) · [Measured video and continuous stills](https://github.com/tobecsw/Thor-Tela/blob/main/BENCHMARK.md). No local engine identity is bundled.


### Official AWQ qualification (2026-12-31)

A separately qualified native 0.6.3 SM110a profile using the official Comfy-Org NVFP4 AWQ file completed two 768×448/124-frame/8-step stereo videos, same native process, independent new prompts. Warm end-to-end 55.270 s, text 0.81 s, 50/50 text layers reused and 50/50 DiT resident. Use the audited root-owned qualification configuration to select the exact verified encoder identity. The isolated mixed-storage test used a scoped read-only source and writable temporary packed-cache lease; normal production storage guards and existing saved model settings are unchanged. [Benchmark](https://github.com/tobecsw/Thor-Tela/blob/main/BENCHMARK.md) · [Official assets](https://github.com/tobecsw/Thor-Foundation/blob/main/GETTING-STARTED.md#%E6%8E%A8%E8%8D%90%E6%9D%83%E9%87%8D--recommended-model-assets).

## Continuous video queue completion / 连续出片终态优化 (2026-12-31)

The external resident broker checks video completion every 250 ms (previously 1 s). The native engine, sampling configuration, FIFO order, artifact validation, cancellation and one-submit contract stay the same. The existing resident startup profile is reused between compatible image and video requests; queue batches keep the selected generation settings and independent seeds.

隔离CPU验收：原版与候选各10条正常/异常状态路径通过，单次提交、身份与超时检查保持。合成终态在0.61秒出现的三次计时中，检测中位耗时从1.0004秒降至0.75089秒。实机空闲时已完成外置适配器切换、Studio/Media健康与重新arm，45GiB池完整可用。此记录是控制层延迟与部署验收，视频生成性能仍见 [统一性能基线](https://github.com/tobecsw/Thor-Tela/blob/main/BENCHMARK.md)。

For continuous work, enqueue compatible tasks consecutively in the existing Studio queue. Prompt, seed, shape, references and image/video endpoint are request-level fields; changes to the startup model/codec/quantization profile use the original checked lifecycle. First frame or reference assets may be prepared while the previous task is rendering; output and reference paths remain individually validated.

2026-12-31 runtime guard update: 75 °C startup/cache growth and switch admission, 85 °C application runtime, unchanged OEM thermal controls. The 47 local exact-boundary/identity/other-guard CPU checks and 19 public fixture checks passed before the reversible six-file deployment; original 80 °C files retained, signed engine and production 9.29 library unchanged. [Official AWQ benchmark and cooling protocol](https://github.com/tobecsw/Thor-Tela/blob/main/BENCHMARK.md#official-awq-cudnn-929).

## Managed startup-profile transitions / 合法配置连拍切换 (2026-12-31)

An already mapped, compatible native request can switch to a new exact startup profile after the previous resident process has released its work/spill, ports, identity, and full 45 GiB pool. The broker re-acquires the original dual locks and verifies the requested signed engine and ports again before starting the new native process. Consecutive jobs using that new profile then stay on the native path, preserving queue order, model settings, seed, prompt, references and quality. A request outside the existing mapper still uses its original checked CLI route. Unproved release, launcher/engine identity, memory/port or safety failure closes admission or returns an explicit error with no automatic resubmission.

实际隔离CPU：A→B→B 原版为首条B走CLI、次条B重新冷启native；新外置候选首条B直接启动合法native、次条B继续复用。21类切换边界（含旧resident释放状态、身份、签名、双锁、端口、准入与POST丢失）及5项锁内启动检查通过，本机和公开适配器分别验证。同配置原逻辑与unsupported fallback保持。实机在空闲时完成外置适配器、两份清单的可逆更新，原Media已arm且45GiB池完整可用。此变更针对连拍工作流；端到端成片速度仍见 [统一性能基线](https://github.com/tobecsw/Thor-Tela/blob/main/BENCHMARK.md)。

Compatible image-to-video and new-prompt tasks already share the same exact startup profile, so they need no extra cold start. When a startup option genuinely changes, the managed transition keeps the first valid request native instead of requiring a separate CLI run. Current signed R6 engine, 9.29 runtime option, 250 ms completion polling and existing 75/85 °C application guards remain unchanged.
