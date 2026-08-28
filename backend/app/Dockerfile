FROM python:3.11.7-slim

ENV DEBIAN_FRONTEND=noninteractive

# 配置阿里云镜像源，移除基础镜像默认源，避免 apt 同时混用多个 Debian 源
RUN rm -f /etc/apt/sources.list.d/debian.sources && \
    printf '%s\n' \
    "deb http://mirrors.aliyun.com/debian/ bookworm main contrib non-free non-free-firmware" \
    "deb http://mirrors.aliyun.com/debian/ bookworm-updates main contrib non-free non-free-firmware" \
    "deb http://mirrors.aliyun.com/debian-security bookworm-security main contrib non-free non-free-firmware" \
    > /etc/apt/sources.list

# 安装必要的构建工具和依赖
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    build-essential \
    python3-dev \
    make \
    libgl1 \
    libgl1-mesa-glx \
    libglu1-mesa \
    libglib2.0-0 \
    libfontconfig1 \
    libfreetype6 \
    libxrender1 \
    libxext6 \
    libx11-6 \
    fonts-dejavu-core \
    fonts-liberation \
    fonts-noto-cjk \
    && rm -rf /var/lib/apt/lists/*

# 配置pip使用阿里云镜像
RUN pip config set global.index-url "https://mirrors.aliyun.com/pypi/simple/" && \
    pip config set global.trusted-host "mirrors.aliyun.com"

# 升级pip
RUN pip install --upgrade pip setuptools wheel

# 设置工作目录
WORKDIR /app

# 先复制依赖文件
COPY requirements.txt /app/

# 一次性解析完整依赖集合，避免分阶段安装造成版本被后续步骤覆盖。
# 任何缺失都应让镜像构建失败，避免运行期才暴露问题。
RUN pip install --no-cache-dir --prefer-binary -r requirements.txt

# 拷贝代码
COPY . /app

# 修改文件权限
RUN chmod -R 755 /app
