# Thor-Studio
Layer 3: runtime adapter and front-end extensions for official Tela-H3-Studio.
Depends on Thor-Foundation resource interface and Thor-Tela launcher. Official Studio is acquired separately; source remains unchanged.
- studio/adapter/thor_studio/: external hooks, JS features, supervisor and native update integration.
- studio/thor_launch.py: small bridge reads Studio's selected model/spill paths, then invokes independent Tela runtime/engine_launch.py.
- studio/deploy_studio.py: explicit --foundation and --tela-launcher paths plus existing native deployment arguments; use --serve to start official Studio via external supervisor.
Use a writable official release directory owned by the unprivileged service account. Do not set THOR_STUDIO_UPDATE_STAGE for ordinary native updates. Legacy candidate-only scripts are retained for comparison, not normal deployment.
Native 0.4.11 to 0.4.12 upgrade succeeded in the Rev.101 integrated baseline. New three-repo split still needs an isolated Thor-U runtime test; no changes were made to the production service.
Preserve the upstream Studio license for source-derived parts.
