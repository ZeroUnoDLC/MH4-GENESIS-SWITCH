"""The versions of the game this tool knows. Hashes are the public ones of MH4UltimateDC's config/versions.json
(SHA-1 of the decompressed .code and of the first 64 bytes of the exheader). Only EUR v1.1.0 is built."""
from collections import namedtuple

from .errors import Refusal

Version = namedtuple("Version", "key name code_sha1 sci_sha1 supported")

TABLE = (
    Version("eur_v110", "EUR v1.1.0 (the update)", "0a927cb1a59d90c8c806fed091b3755cd518b3f8",
            "4b616a9ab78781213c1bffa1840d623f7d5cfe7d", True),
    Version("usa_v130", "USA v1.3.0 (the update)", "c9225f87ca3f65e8537484d029b08b8b04c3717d",
            "df862f7556cd8ec22496512a358bd639a98e3cdd", False),
    Version("usa_v010", "USA v0.1.0 (the base game, without the update)", "6fac6b17f64e453a1c70b5727787fd1618119917",
            "58a5f5e1f9ff58a4339d0ea74fa9e8838f7720ba", False),
    Version("eur_v100", "EUR v1.0.0 (the base game, without the update)", "af19fba3a7e5150b55edfd2e2675dc24bfcabc06",
            "ac9ab031eddf01007f4502fa5bda92caba8fa5c7", False),
)


def identify(code_sha1, sci_sha1):
    """The known version whose code hash is `code_sha1`, or None. (The exheader hash is checked by require_eur110.)"""
    code = (code_sha1 or "").lower()
    for v in TABLE:
        if v.code_sha1 == code:
            return v
    return None


def require_eur110(code_sha1, sci_sha1):
    v = identify(code_sha1, sci_sha1)
    if v is None:
        raise Refusal(
            f"unknown game version: the update's code has SHA-1 {code_sha1} and its exheader {sci_sha1}. "
            "Only EUR v1.1.0 (the update of the European release) is supported.",
            f"versión desconocida: el código de la actualización tiene SHA-1 {code_sha1} y su exheader {sci_sha1}. "
            "Sólo se admite EUR v1.1.0 (la actualización de la versión europea).")
    if not v.supported:
        if "base game" in v.name:
            raise Refusal(
                f"this is {v.name}: the update is missing. Give the update .cia of the EUR v1.1.0 release "
                "(the base game alone is v1.0.0 and is not supported).",
                f"esto es {v.name}: falta la actualización. Usa el .cia de la actualización EUR v1.1.0.")
        raise Refusal(
            f"this is {v.name}: this release only supports EUR v1.1.0.",
            f"esto es {v.name}: esta versión sólo admite EUR v1.1.0.")
    if (sci_sha1 or "").lower() != v.sci_sha1:
        raise Refusal(
            f"the code is EUR v1.1.0 but the exheader hash is {sci_sha1}, not the expected one: "
            "the exheader and the code are not from the same dump.",
            f"el código es EUR v1.1.0 pero el hash del exheader es {sci_sha1}: no son del mismo volcado.")
    return v
