#!/usr/bin/env -S PYTHONPATH=../../../tools/extract-utils python3
#
# SPDX-FileCopyrightText: 2024 The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#

import sys

from extract_utils.file import File
from extract_utils.fixups_blob import (
    blob_fixup,
    blob_fixups_user_type,
)
from extract_utils.fixups_lib import (
    lib_fixup_remove,
    lib_fixups,
    lib_fixups_user_type,
)
from extract_utils.main import (
    ExtractUtils,
    ExtractUtilsModule,
)
from extract_utils.makefiles import (
    MakefilesCtx,
    ProductPackagesCtx,
    write_product_copy_files,
)

namespace_imports = [
    'device/motorola/liber',
    'hardware/motorola',
    'hardware/qcom/sm8150/gps',
    'hardware/qcom-caf/sm8150',
    'hardware/qcom-caf/wlan',
    'vendor/qcom/opensource/commonsys/display',
    'vendor/qcom/opensource/commonsys-intf/display',
    'vendor/qcom/opensource/dataservices',
    'vendor/qcom/opensource/display',
]


def lib_fixup_vendor_suffix(lib: str, partition: str, *args, **kwargs):
    return f'{lib}_{partition}' if partition == 'vendor' else None


lib_fixups: lib_fixups_user_type = {
    **lib_fixups,
    (
        'libmmosal',
        'motorola.hardware.popup@1.0',
        'vendor.qti.hardware.fm@1.0',
        'vendor.qti.imsrtpservice@3.0',
    ): lib_fixup_vendor_suffix,
    (
        'libqsap_sdk',
        'libwpa_client',
    ): lib_fixup_remove,
}

blob_fixups: blob_fixups_user_type = {
    ('product/etc/permissions/vendor.qti.hardware.data.connection-V1.0-java.xml',
     'product/etc/permissions/vendor.qti.hardware.data.connection-V1.1-java.xml'): blob_fixup()
        .regex_replace('xml version="2.0"', 'xml version="1.0"'),
    'system_ext/etc/permissions/moto-telephony.xml': blob_fixup()
        .regex_replace('system/framework', 'system/system_ext/framework'),
    ('vendor/lib64/hw/camera.qcom.so',
     'vendor/lib64/hw/com.qti.chi.override.so'): blob_fixup()
        .binary_regex_replace(b'camera.mot.is.coming.cts', b'vendor.camera.coming.cts'),
    'vendor/lib64/libwvhidl.so': blob_fixup()
        .add_needed('libcrypto_shim.so'),
    'vendor/lib64/sensors.moto.so': blob_fixup()
        .add_needed('libbase_shim.so'),
}  # fmt: skip

# Hand-shipped ath10k WCN3990 Wi-Fi firmware for Linux 6.6 (not listed in
# proprietary-files.txt; kept in vendor/motorola/liber/proprietary/).
EXTRA_ATH10K_FIRMWARE = [
    File('vendor/firmware/ath10k/WCN3990/hw1.0/board-2.bin'),
    File('vendor/firmware/ath10k/WCN3990/hw1.0/firmware-5.bin'),
]


def _write_section_header(
    ctx: MakefilesCtx,
    packages_ctx: ProductPackagesCtx,
    title: str,
):
    ctx.bp_out.write(
        '\n// ============================================================================\n'
        f'// {title}\n'
        '// ============================================================================\n'
    )
    ctx.product_mk_out.write(
        '\n# ============================================================================\n'
        f'# {title}\n'
        '# ============================================================================\n'
    )


def _liber_pre_makefile_fn(
    ctx: MakefilesCtx,
    packages_ctx: ProductPackagesCtx,
):
    _write_section_header(
        ctx, packages_ctx, 'Liber blobs (extracted from Liber RPIS31.Q2-42-25-1)'
    )


def _liber_post_makefile_fn(
    ctx: MakefilesCtx,
    packages_ctx: ProductPackagesCtx,
):
    ctx.product_mk_out.write(
        '\n# Hand-shipped ath10k WCN3990 firmware for Linux 6.6 Wi-Fi\n'
    )
    write_product_copy_files(ctx, packages_ctx, EXTRA_ATH10K_FIRMWARE)


def _hanoip_pre_makefile_fn(
    ctx: MakefilesCtx,
    packages_ctx: ProductPackagesCtx,
):
    _write_section_header(
        ctx,
        packages_ctx,
        'SM6150 common blobs (extracted from Hanoip S2RI32.32-20-9-9-2)',
    )


# Note: Blobs are split by source firmware to preserve provenance:
#   - proprietary-files.txt: extracted from Liber RPIS31.Q2-42-25-1
#   - proprietary-files-hanoip.txt: extracted from Hanoip S2RI32.32-20-9-9-2
module = ExtractUtilsModule(
    'liber',
    'motorola',
    blob_fixups=blob_fixups,
    lib_fixups=lib_fixups,
    namespace_imports=namespace_imports,
    skip_main_proprietary_file=True,
)
liber_pf = module.add_proprietary_file(
    'proprietary-files.txt',
    pre_makefile_generation_fn=_liber_pre_makefile_fn,
    post_makefile_generation_fn=_liber_post_makefile_fn,
)
hanoip_pf = module.add_proprietary_file(
    'proprietary-files-hanoip.txt',
    pre_makefile_generation_fn=_hanoip_pre_makefile_fn,
)


def _select_provenance_from_argv():
    args = sys.argv[1:]
    only_liber = '--only-liber' in args
    only_hanoip = '--only-hanoip' in args
    regen_only = '-m' in args or '--regenerate_makefiles' in args
    show_help = '-h' in args or '--help' in args

    if show_help or regen_only:
        return None

    if only_liber and only_hanoip:
        sys.stderr.write(
            'Error: --only-liber and --only-hanoip are mutually exclusive.\n'
        )
        sys.exit(2)

    if not only_liber and not only_hanoip:
        sys.stderr.write(
            'Error: standalone liber combines two firmware provenances:\n'
            '  - proprietary-files.txt        (Liber RPIS31.Q2-42-25-1)\n'
            '  - proprietary-files-hanoip.txt (Hanoip S2RI32.32-20-9-9-2)\n'
            'To avoid cross-overwriting blobs or wiping the vendor tree, pass one of:\n'
            '  --only-liber <liber-dump>     extract only Liber blobs (forces -n)\n'
            '  --only-hanoip <hanoip-dump>   extract only Hanoip blobs (forces -n)\n'
            '  -m / --regenerate_makefiles   regenerate Android.bp and liber-vendor.mk for both\n'
        )
        sys.exit(2)

    flag = '--only-liber' if only_liber else '--only-hanoip'
    sys.argv = [sys.argv[0]] + [a for a in args if a != flag]
    if '-n' not in sys.argv and '--no-cleanup' not in sys.argv:
        sys.argv.insert(1, '-n')

    return (liber_pf, hanoip_pf) if only_liber else (hanoip_pf, liber_pf)


if __name__ == '__main__':
    selection = _select_provenance_from_argv()
    if selection is not None:
        selected_pf, _ = selection
        # Extract and update only the selected firmware list; restore and parse
        # both full lists right before makefile generation so output stays complete.
        module.proprietary_files = [selected_pf]
        utils = ExtractUtils.device(module)
        _orig_write_makefiles = utils.write_makefiles

        def _write_all_makefiles():
            for pf in (liber_pf, hanoip_pf):
                pf.init_file_list(module, None)
                pf.parse()
            module.proprietary_files = [liber_pf, hanoip_pf]
            _orig_write_makefiles()

        utils.write_makefiles = _write_all_makefiles
    else:
        utils = ExtractUtils.device(module)
    utils.run()
