#!/bin/bash
# 临时安装脚本：在容器内手动安装依赖

# 配置pip使用阿里云镜像
pip config set global.index-url "https://mirrors.aliyun.com/pypi/simple/"
pip config set global.trusted-host "mirrors.aliyun.com"

# 安装redis
pip install redis==5.0.0

# 安装其他依赖
pip install -r requirements.txt
