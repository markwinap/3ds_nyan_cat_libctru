sudo installer -pkg devkitpro-pacman-installer.pkg -target /
sudo (dkp-)pacman -S 3ds-dev

## ENV VARS

export DEVKITPRO=/opt/devkitpro
export DEVKITARM=${DEVKITPRO}/devkitARM
export DEVKITPPC=${DEVKITPRO}/devkitPPC
export PATH=${DEVKITPRO}/tools/bin:$PATH