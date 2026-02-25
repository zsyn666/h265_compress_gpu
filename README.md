# H.265 GPU 视频压缩工具

基于 FFmpeg 和 NVIDIA NVENC 的高性能视频批量压缩工具，支持 GPU 硬件加速。

## 功能特性

- 🚀 NVIDIA GPU 硬件加速（NVENC）
- 📁 批量处理，支持递归遍历子目录
- 🎵 音频响度标准化
- 📋 自动复制非视频文件（图片、字幕等）
- ⏭️ 智能跳过已处理文件
- 📊 实时进度显示和详细日志

## 系统要求

- Python 3.6+
- FFmpeg（需编译 NVENC 支持）
- NVIDIA 显卡 + 最新驱动
- Windows/Linux/macOS

## 安装依赖

```bash
pip install tqdm
```

## 使用方法

1. 编辑 `h265_compress_gpu.py` 配置区：

```python
INPUT_DIR = Path(r"M:\test")      # 源视频文件夹
OUTPUT_DIR = Path(r"I:\test")     # 输出文件夹
CRF = 33                          # 质量控制 (18-35)
PRESET = "p6"                     # 编码速度 (p1-p7)
```

2. 运行脚本：

```bash
python h265_compress_gpu.py
```

## 配置说明

| 参数 | 说明 | 推荐值 |
|------|------|--------|
| CRF | 质量控制，越小越清晰 | 28-33 |
| PRESET | 编码速度，p7 最慢质量最好 | p6 |
| AUDIO_BITRATE | 音频码率 | 96k |
| TARGET_LOUDNESS | 目标响度 (LUFS) | -15.0 |

## 支持的视频格式

mp4, mkv, avi, mov, flv, wmv, rmvb, 3gp, ts, m2ts, webm 等 50+ 种格式

## 许可证

MIT License
