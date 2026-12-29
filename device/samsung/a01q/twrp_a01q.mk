$(call inherit-product, $(SRC_TARGET_DIR)/product/base.mk)
$(call inherit-product, vendor/twrp/config/common.mk)
$(call inherit-product, device/samsung/a01q/device.mk)

PRODUCT_DEVICE := a01q
PRODUCT_NAME := twrp_a01q
PRODUCT_BRAND := samsung
PRODUCT_MODEL := Galaxy A01
PRODUCT_MANUFACTURER := samsung
