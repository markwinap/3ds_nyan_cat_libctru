# Build the .3dsx with the official devkitPro image: devkitARM plus the
# 3ds-dev group (libctru, citro3d, citro2d, tex3ds).
#
# Works with any docker context, including remote ones
# (`docker context use remote-server`): the source is transferred as the build
# context and the artifacts are copied back out with `docker cp` (see
# `make docker`), so no bind mount has to exist on the daemon's machine.

FROM devkitpro/devkitarm:latest

# TARGET := $(notdir $(CURDIR)) in the Makefile, so keep the project folder
# name inside the image — otherwise the output would be build.3dsx.
# `make docker` passes it via --build-arg; the default matches this repo.
ARG PROJECT_DIR=3ds_nyan_cat_libctru
COPY . /${PROJECT_DIR}/
WORKDIR /${PROJECT_DIR}

RUN make -j"$(nproc)"
