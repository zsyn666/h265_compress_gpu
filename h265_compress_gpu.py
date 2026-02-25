#!/usr/bin/env python3
import os
import sys
import subprocess
import json
import logging
import shutil
from pathlib import Path
from tqdm import tqdm

# ==================== 配置区 ====================
INPUT_DIR = Path(r"M:\test")          # 源视频文件夹
OUTPUT_DIR = Path(r"I:\test")    # 输出文件夹
CRF = 33                             # 质量控制 (18-35, 越小越清晰，建议28-32)
PRESET = "p6"                         # p1-p7 (p7 最慢质量最好) 或 slow/medium/fast
GPU_ID = 0                            # 多 GPU 时指定设备编号
SKIP_EXISTING = True                 # 跳过已存在的输出文件

# 音频配置
AUDIO_CODEC = "aac"                  # 音频编码器
AUDIO_BITRATE = "96k"               # 音频码率 (64k/96k/128k/192k)
AUDIO_SAMPLE_RATE = "44100"          # 音频采样率 (44100/48000)
AUDIO_CHANNELS = 2                   # 音频声道数 (1=单声道, 2=立体声)
NORMALIZE_LOUDNESS = True            # 是否标准化音频响度
TARGET_LOUDNESS = -15.0              # 目标响度 (LUFS)，推荐 -16 到 -23

# 文件处理配置
COPY_NON_VIDEO_FILES = True          # 是否复制所有非视频文件（图片、文档、字幕等）
# ==============================================

# 支持的视频扩展名
VIDEO_EXTENSIONS = {
    "rm", "rmvb", "3gp", "3g2", "mpg", "mpeg", "mod", "ts", "dvr-ms", "dv", "dav",
    "m2t", "m2ts", "mts", "mov", "qt", "dif", "wmv", "asf", "vfw", "avi", "avs",
    "amv", "av", "mkv", "webm", "mp4", "flv", "fli", "gif", "dat", "vob", "xv",
    "yuv", "cpk", "trp", "bik", "ogg", "ogv", "ogm", "ifv", "h264", "x264", "264",
    "h265", "x265", "265", "m4v", "f4v", "m3u8"
}

# 日志配置
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler("h265_compress.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

def check_gpu_support():
    """检测 NVIDIA GPU 和 NVENC 支持"""
    try:
        result = subprocess.run(
            ["ffmpeg", "-hide_banner", "-encoders"],
            capture_output=True, text=True, check=True
        )
        if "hevc_nvenc" in result.stdout:
            logger.info("✅ 检测到 NVIDIA NVENC H.265 编码器")
            # 检查 GPU 信息
            try:
                gpu_info = subprocess.run(
                    ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
                    capture_output=True, text=True, check=True
                )
                logger.info(f"🎮 GPU: {gpu_info.stdout.strip()}")
            except:
                logger.warning("⚠️  无法获取 GPU 信息（nvidia-smi 未安装或不可用）")
            return True
        else:
            logger.error("❌ 未检测到 hevc_nvenc 编码器，请确认：")
            logger.error("   1. 已安装 NVIDIA 驱动")
            logger.error("   2. FFmpeg 编译时启用了 --enable-nvenc")
            return False
    except FileNotFoundError:
        logger.error("❌ FFmpeg 未安装或不在 PATH 中")
        return False

def get_video_files(root_dir):
    """递归获取所有支持格式的视频文件"""
    files = []
    for ext in VIDEO_EXTENSIONS:
        pattern = f"**/*.{ext}"
        try:
            matches = list(Path(root_dir).rglob(pattern))
            files.extend(matches)
        except Exception as e:
            logger.warning(f"⚠️  遍历 {pattern} 时出错: {e}")
    files = sorted(set(files))  # 去重 + 排序
    logger.info(f"📁 找到 {len(files)} 个视频文件")
    return files

def get_non_video_files(root_dir):
    """递归获取所有非视频文件"""
    all_files = []
    try:
        # 获取所有文件
        for item in Path(root_dir).rglob("*"):
            if item.is_file():
                all_files.append(item)
    except Exception as e:
        logger.warning(f"⚠️  遍历文件时出错: {e}")
    
    # 过滤掉视频文件
    video_files_set = set(get_video_files(root_dir))
    non_video_files = [f for f in all_files if f not in video_files_set]
    non_video_files = sorted(non_video_files)
    
    logger.info(f"� 找到 {len(non_video_files)} 个非视频文件")
    return non_video_files

def copy_file(input_path, output_path):
    """复制文件到目标目录"""
    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(input_path, output_path)  # copy2 保留元数据
        if output_path.exists():
            size = input_path.stat().st_size / 1024 / 1024
            logger.info(f"✅ 复制: {input_path.name} ({size:.2f}MB)")
            return True
        else:
            logger.error(f"❌ 复制失败: {output_path}")
            return False

def compress_video(input_path, output_path):
    """使用 NVENC 进行 H.265 压缩"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    # 构建音频滤镜
    audio_filter = ""
    if NORMALIZE_LOUDNESS:
        audio_filter = f"loudnorm=I={TARGET_LOUDNESS}:TP=-1.5:LRA=11:print_format=summary"
    
    # 构建 FFmpeg 命令
    cmd = [
        "ffmpeg", "-hwaccel", "cuda", "-hwaccel_device", str(GPU_ID),
        "-hide_banner", "-loglevel", "error", "-stats",
        "-i", str(input_path),
        # 视频编码设置
        "-c:v", "hevc_nvenc",
        "-preset", PRESET,
        "-cq", str(CRF),          # NVENC 使用 -cq 代替 -crf
        "-b:v", "0",              # 启用 VBR 模式（配合 -cq）
        "-rc:v", "vbr_hq",        # 高质量 VBR
        "-qmin", "0", "-qmax", "51",
    ]
    
    # 添加音频滤镜（如果启用）
    if audio_filter:
        cmd.extend(["-af", audio_filter])
    
    # 添加音频编码设置
    cmd.extend([
        "-c:a", AUDIO_CODEC,
        "-b:a", AUDIO_BITRATE,
        "-ar", AUDIO_SAMPLE_RATE,
        "-ac", str(AUDIO_CHANNELS),
        # 其他设置
        "-movflags", "+faststart",
        "-map_metadata", "0",
        "-y", str(output_path)
    ])
    
    try:
        subprocess.run(cmd, check=True, capture_output=True)
        # 验证输出文件
        if output_path.exists() and output_path.stat().st_size > 0:
            orig_size = input_path.stat().st_size / 1024 / 1024
            new_size = output_path.stat().st_size / 1024 / 1024
            ratio = (1 - new_size / orig_size) * 100 if orig_size > 0 else 0
            logger.info(f"✅ {input_path.name} | {orig_size:.1f}MB → {new_size:.1f}MB ({ratio:.1f}% 节省)")
            return True
        else:
            logger.error(f"❌ 输出文件无效: {output_path}")
            return False
    except subprocess.CalledProcessError as e:
        logger.error(f"❌ 处理失败 {input_path.name}: {e.stderr.decode().strip()}")
        if output_path.exists():
            output_path.unlink()  # 删除损坏文件
        return False

def main():
    if not check_gpu_support():
        sys.exit(1)
    
    if not INPUT_DIR.exists():
        logger.error(f"❌ 输入目录不存在: {INPUT_DIR}")
        sys.exit(1)
    
    video_files = get_video_files(INPUT_DIR)
    if not video_files:
        logger.warning("⚠️  未找到任何视频文件")
        sys.exit(0)
    
    # 过滤已处理文件
    if SKIP_EXISTING:
        todo = []
        for f in video_files:
            rel = f.relative_to(INPUT_DIR)
            out = OUTPUT_DIR / rel.with_suffix(".mp4")  # 统一输出为 .mp4
            if not out.exists():
                todo.append((f, out))
            else:
                logger.info(f"⏭️  跳过（已存在）: {rel}")
        video_files = todo
    else:
        video_files = [(f, OUTPUT_DIR / f.relative_to(INPUT_DIR).with_suffix(".mp4")) for f in video_files]
    
    logger.info(f"▶️  待处理: {len(video_files)} 个文件")
    logger.info(f"⚙️  视频参数: CRF={CRF}, Preset={PRESET}, GPU={GPU_ID}")
    loudness_info = f" (标准化到 {TARGET_LOUDNESS} LUFS)" if NORMALIZE_LOUDNESS else ""
    logger.info(f"🎵 音频参数: {AUDIO_CODEC} {AUDIO_BITRATE} {AUDIO_SAMPLE_RATE}Hz {AUDIO_CHANNELS}ch{loudness_info}")
    
    # 处理视频文件
    success, failed = 0, 0
    for input_path, output_path in tqdm(video_files, desc="压缩视频", unit="file"):
        if compress_video(input_path, output_path):
            success += 1
        else:
            failed += 1
    
    logger.info(f"\n🎬 视频处理完成！成功: {success} | 失败: {failed}")
    
    # 处理非视频文件
    if COPY_NON_VIDEO_FILES:
        logger.info("\n" + "="*50)
        logger.info("开始复制非视频文件...")
        non_video_files = get_non_video_files(INPUT_DIR)
        
        if non_video_files:
            # 过滤已存在的文件
            if SKIP_EXISTING:
                todo_files = []
                for f in non_video_files:
                    rel = f.relative_to(INPUT_DIR)
                    out = OUTPUT_DIR / rel
                    if not out.exists():
                        todo_files.append((f, out))
                    else:
                        logger.info(f"⏭️  跳过（已存在）: {rel}")
                non_video_files = todo_files
            else:
                non_video_files = [(f, OUTPUT_DIR / f.relative_to(INPUT_DIR)) for f in non_video_files]
            
            logger.info(f"� 待复制: {len(non_video_files)} 个文件")
            
            file_success, file_failed = 0, 0
            for input_path, output_path in tqdm(non_video_files, desc="复制文件", unit="file"):
                if copy_file(input_path, output_path):
                    file_success += 1
                else:
                    file_failed += 1
            
            logger.info(f"\n� 文件复制完成！成功: {file_success} | 失败: {file_failed}")
        else:
            logger.info("⚠️  未找到任何非视频文件")
    
    logger.info(f"\n📦 输出目录: {OUTPUT_DIR.resolve()}")
    logger.info("="*50)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        logger.info("\n⚠️  用户中断，程序退出")
        sys.exit(1)