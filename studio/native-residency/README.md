# Optional native Serve residency (external Thor Studio adapter)

This source-only reference implements the independently qualified native Serve path for a manually qualified Tela 0.6.3 SM110a installation. It does not ship an engine, model, key, or a machine's configuration. It does not enable Serve automatically in the older public R3/R4 launcher. A compatible signed engine and paired external launcher must be qualified by the operator first.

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

These are local hardware observations, not a public engine release or a guarantee of every possible model/ref/geometry combination. The older one-shot path, original guard targets, and the previous qualified rollback remain required.

## Post-processing after a draft is accepted

When the installed engine qualifies standalone pixel upscaling, the completed MP4 can be passed to the original RelayVSR/SeedVR2 standalone `-i` path. TaoMate latent refinement instead needs the original generation recipe, seed and reference inputs; it is not simply a standalone MP4 filter. Chained pixel upscaling hard-deloads stage A; the adapter intentionally releases the primary model and preserves original CLI settings rather than pretending to keep it resident. See [upstream Tela v0.6.3 upscaling task](https://github.com/sfumato-ai/tela/blob/v0.6.3/skills/tela/tasks/upscale.md).
