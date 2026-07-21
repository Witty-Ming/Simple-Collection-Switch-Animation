import bpy

from . import zh_HANS


TRANSLATION_DOMAIN = "easy_collection_visibility_keyframes"
LANGS = {
    "zh_CN": zh_HANS.data,
    "zh_HANS": zh_HANS.data,
}
TRANSLATIONS_DICT = {}


def build_translations_dict():
    translations_dict = {}
    for language_code, data in LANGS.items():
        language_dict = translations_dict.setdefault(language_code, {})
        for source, translated in data.items():
            language_dict[("Operator", source)] = translated
            language_dict[("*", source)] = translated
            language_dict[(TRANSLATION_DOMAIN, source)] = translated
    return translations_dict


def register():
    global TRANSLATIONS_DICT
    TRANSLATIONS_DICT = build_translations_dict()
    try:
        bpy.app.translations.unregister(TRANSLATION_DOMAIN)
    except ValueError:
        pass
    bpy.app.translations.register(TRANSLATION_DOMAIN, TRANSLATIONS_DICT)


def unregister():
    global TRANSLATIONS_DICT
    try:
        bpy.app.translations.unregister(TRANSLATION_DOMAIN)
    except ValueError:
        pass
    TRANSLATIONS_DICT = {}
