# Thor-Studio

**极简维护 · 能力解锁 · 性能调优**
**Minimal Maintenance · Capability Unlocking · Performance Tuning**

[中文](#中文) | [English](#english) | [v0.1.0 Release / 发布说明](RELEASE.md)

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
