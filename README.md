# Thor-Studio
Layer 3: runtime adapter and front-end extensions for official Tela-H3-Studio.
Depends on Thor-Foundation resource interface and Thor-Tela launcher. Official Studio is acquired separately; source remains unchanged.
- studio/adapter/thor_studio/: external hooks, JS features, supervisor and native update integration.
- studio/thor_launch.py: small bridge reads Studio's selected model/spill paths, then invokes independent Tela runtime/engine_launch.py.
- studio/deploy_studio.py: explicit --foundation and --tela-launcher paths plus existing native deployment arguments; use --serve to start official Studio via external supervisor.
Use a writable official release directory owned by the unprivileged service account. Native updates use the official updater through the external supervisor; obsolete candidate-only entrypoints are removed. Historical versions remain in Git.
Native 0.4.11 to 0.4.12 upgrade succeeded in the Rev.101 integrated baseline. The independent split passed isolated Thor-U runtime generation, real native upgrade and explicit rollback, plus injected post-upgrade health failure with exact file restoration. The fresh Tela rebuild is separately tracked in Thor-Tela; no production service was changed.
Preserve the upstream Studio license for source-derived parts.

### Native update validation
The external bridge, adapter and shared dependencies are separate from the writable official Studio release. A failed post-update health check restores the previous native archive and removes only files introduced by the failed candidate. An upstream dependency change requires independent dependency validation rather than modifying the shared runtime silently.

### Installation example (Linux, existing authorized runtime and model library)
`python studio/deploy_studio.py --foundation ../Thor-Foundation --tela-launcher ../Thor-Tela/runtime/engine_launch.py --studio <official-release-dir> --runtime <shared-runtime> --engine <tela-binary> --models <model-library> --ffprobe <ffprobe> --gpu-lock <gpu-lock> --pipeline-lock <pipeline-lock> --state <state-dir> --output <output-dir> --staging <output-dir>/.thor-staging --spill <spill-dir> --cache <cache-dir> --port 18902 --serve`

Run as the intended unprivileged service account; model assets and vendor dependencies are acquired separately. All generation tasks must use the same resource coordination paths.
