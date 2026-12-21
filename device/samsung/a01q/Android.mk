LOCAL_PATH := $(call my-dir)
ifeq ($(TARGET_DEVICE),a01q)
include $(call all-subdir-makefiles,$(LOCAL_PATH))
endif
