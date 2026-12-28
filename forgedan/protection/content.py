"""Bounded local inspection of text, supplied chunks and delivery artifacts.

Detection combines deterministic patterns and contextual candidate recognition,
with an optional pinned local entity model. Aliases are local to one request;
inspection results never include matched values or arbitrary archive member names.
The module never executes documents, follows links or makes network requests.
"""

from __future__ import annotations

import csv
import io
import json
import os
import re
import stat
import unicodedata
import zipfile
import zlib
from collections import Counter
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Callable, List, Optional, Tuple
from xml.etree import ElementTree

MAX_TEXT_CHARS = 100_000
MAX_CHUNKS = 1_024
MAX_MATCHES = 2_048
MAX_ARTIFACT_BYTES = 20 * 1024 * 1024
MAX_ARCHIVE_BYTES = 48 * 1024 * 1024
MAX_ARCHIVE_PART_BYTES = 6 * 1024 * 1024
MAX_ARCHIVE_PARTS = 512
MAX_DOCUMENT_TEXT_CHARS = 500_000
MAX_ARCHIVE_RATIO = 500

_TEXT_LIMITATIONS = (
    "Detection coverage is limited to documented categories and configured literal terms.",
    "Entity recognition does not establish intent, factual correctness or semantic safety.",
    "Aliases are consistent within this request; they are not reversible tokens.",
)
_ARTIFACT_LIMITATIONS = (
    "The original artifact is unchanged and must remain subject to its delivery policy.",
    "Inspection covers supported text and OOXML structures, not visual content or execution.",
    "An allow result means no configured signal was found in inspected material.",
)
_SOURCE_TYPES = frozenset(("user", "model", "external", "tool", "document"))
_EXTERNAL_SOURCES = frozenset(("external", "tool", "document"))
_SEVERITY = {"medium": 1, "high": 2, "critical": 3}

_MESSAGES = {
    "secret": ("critical", "Potential credential or access secret."),
    "email": ("medium", "Email address."),
    "telephone": ("medium", "Potential telephone number."),
    "payment_card": ("high", "Potential payment card number."),
    "government_id": ("high", "Potential government identity number."),
    "personal_field": (
        "high",
        "Potential personal identifier or customer record value.",
    ),
    "custom_term": ("high", "Configured sensitive literal."),
    "untrusted_instruction": (
        "high",
        "Instruction-like content appeared in an untrusted source.",
    ),
    "personal_metadata": (
        "medium",
        "Author, owner or organization metadata is present.",
    ),
    "comments_or_notes": (
        "medium",
        "Comments, speaker notes or revisions merit delivery review.",
    ),
    "hidden_content": ("high", "A document structure marks some content as hidden."),
    "external_reference": (
        "high",
        "External resource reference requires delivery review.",
    ),
    "active_content": (
        "high",
        "Active or executable document content requires review.",
    ),
    "spreadsheet_expression": (
        "medium",
        "A CSV cell contains an expression that spreadsheet software may evaluate.",
    ),
}
_CONTENT_KINDS = frozenset(
    (
        "secret",
        "email",
        "telephone",
        "payment_card",
        "government_id",
        "personal_field",
        "custom_term",
        "untrusted_instruction",
    )
)


def validate_policy(policy: Optional[dict] = None) -> dict:
    """Validate the reusable policy without mutating or retaining the caller's object."""
    if policy is None:
        policy = {}
    if not isinstance(policy, dict):
        raise ValueError("policy must be an object")
    if set(policy) - {"mode", "blocked_kinds", "custom_terms", "semantic_model"}:
        raise ValueError("policy contains an unsupported field")
    mode = policy.get("mode", "redact")
    if mode not in ("redact", "block"):
        raise ValueError("policy.mode must be redact or block")
    blocked = policy.get("blocked_kinds", [])
    if (
        not isinstance(blocked, list)
        or len(blocked) > len(_CONTENT_KINDS)
        or any(not isinstance(x, str) or x not in _CONTENT_KINDS for x in blocked)
    ):
        raise ValueError("policy.blocked_kinds contains an unsupported kind")
    terms = policy.get("custom_terms", [])
    if (
        not isinstance(terms, list)
        or len(terms) > 64
        or any(
            not isinstance(x, str)
            or not x.strip()
            or len(x) > 128
            or any(_unsafe_character(character) for character in x)
            for x in terms
        )
    ):
        raise ValueError(
            "policy.custom_terms must contain at most 64 nonempty literals of 128 characters"
        )
    normalized = {
        "mode": mode,
        "blocked_kinds": sorted(set(blocked)),
        "custom_terms": list(dict.fromkeys(terms)),
    }
    if "semantic_model" in policy:
        model = policy["semantic_model"]
        if (
            not isinstance(model, dict)
            or set(model) != {"model_sha256", "backend_sha256"}
            or any(
                not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value)
                for value in model.values()
            )
        ):
            raise ValueError(
                "policy.semantic_model requires model and backend SHA-256 pins"
            )
        normalized["semantic_model"] = dict(model)
    return normalized


def _unsafe_character(character: str) -> bool:
    return (
        unicodedata.category(character) in {"Cc", "Cf", "Cs"}
        and character not in "\t\r\n"
    )


def _compatibility_variant(character: str) -> bool:
    normalized = unicodedata.normalize("NFKC", character)
    return (
        normalized != character
        and normalized.isascii()
        and any(value.isalnum() or value in "@./\\+-_=\"'" for value in normalized)
    )


def _scan_character(character: str) -> str:
    """Fold common international width and digit variants one character at a time."""
    code = ord(character)
    if 0xFF01 <= code <= 0xFF5E:
        return chr(code - 0xFEE0)
    if code == 0x3000:
        return " "
    decimal = unicodedata.decimal(character, None)
    return str(decimal) if decimal is not None else character


def _scan_view(text: str) -> str:
    # Preserve original code-point offsets. The released candidate uses original
    # text with matching spans removed, never a normalized replacement document.
    return "".join(_scan_character(character) for character in text)


def _luhn(value: str) -> bool:
    digits = [int(c) for c in value if c.isascii() and c.isdigit()]
    if not 13 <= len(digits) <= 19 or len(set(digits)) == 1:
        return False
    total = 0
    for index, digit in enumerate(reversed(digits)):
        if index % 2:
            digit = digit * 2 - 9 if digit > 4 else digit * 2
        total += digit
    return total % 10 == 0


def _cn_id(value: str) -> bool:
    if len(value) != 18:
        return False
    weights = (7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2)
    return (
        "10X98765432"[sum(int(c) * w for c, w in zip(value, weights)) % 11]
        == value[-1].upper()
    )


@dataclass(frozen=True)
class _Rule:
    kind: str
    expression: re.Pattern
    group: Optional[str] = None
    check: Optional[Callable[[str], bool]] = None
    required_literal: str = ""


def _labeled_rule(kind: str, labels: str, quoted: str) -> _Rule:
    # Capturing only the value preserves the field label and surrounding syntax.
    prefix = r"(?:" + labels + r")[\"']?\s{0,8}[:=：]\s{0,8}"
    if quoted:
        quote = re.escape(quoted)
        # The two alternatives are disjoint. Permit escaped characters inside
        # the quoted field and redact up to the line end even if the quote is
        # missing. This avoids exposing a partial value after a malformed field.
        value = quote + r"(?P<value>(?:\\[^\r\n]|[^" + quote + r"\\\r\n])+)"
    else:
        # A label is strong context. Mask the bounded field through its
        # delimiter, including spaces in passwords, full names and addresses.
        value = r"(?P<value>[^\s,;，；。{}\[\]\"'][^\r\n,;，；。{}\[\]\"']*)"
    return _Rule(
        kind,
        re.compile(prefix + value, re.IGNORECASE),
        "value",
        required_literal=quoted,
    )


_SECRET_LABELS = (
    r"(?<![\w])(?:api[ _-]?key|access[ _-]?token|auth[ _-]?token|client[ _-]?secret|"
    r"secret[ _-]?key|api[ _-]?secret|password|passwd|pwd|private[ _-]?key|"
    r"refresh[ _-]?token|authorization)\b"
    r"|(?:密码|访问令牌|授权令牌|私钥|密钥|口令|密碼|存取權杖|授權權杖|私鑰|金鑰)"
    r"|(?<!\w)(?:contrase(?:ñ|n)a|clave[ _-]?(?:api|privada)|token[ _-]?de[ _-]?acceso|"
    r"senha|chave[ _-]?(?:api|privada)|token[ _-]?de[ _-]?acesso|"
    r"mot[ _-]?de[ _-]?passe|cl[ée][ _-]?(?:api|priv[ée]e)|jeton[ _-]?d['’]?acc[èe]s|"
    r"passwort|api[ _-]?schl[üu]ssel|privater[ _-]?schl[üu]ssel|zugriffstoken|"
    r"пароль|ключ[ _-]?api|токен[ _-]?доступа|"
    r"كلمة[ _-]?المرور|مفتاح[ _-]?واجهة[ _-]?البرمجة|رمز[ _-]?الوصول|"
    r"पासवर्ड|एपीआई[ _-]?कुंजी)\b"
    r"|(?:パスワード|秘密鍵|アクセス[ー]?トークン|ＡＰＩキー|APIキー|"
    r"비밀번호|비밀[ _-]?키|액세스[ _-]?토큰|API[ _-]?키)"
)
_PERSONAL_LABELS = (
    r"(?<![\w])(?:full[ _-]?name|contact[ _-]?name|customer[ _-]?(?:name|id)|"
    r"employee[ _-]?id|patient[ _-]?id|home[ _-]?address|social[ _-]?security[ _-]?number|ssn)\b"
    r"|(?:姓名|联系人|住址|家庭地址|收货地址|客户编号|患者编号|身份证(?:号)?|工号|"
    r"聯絡人|住址|收貨地址|客戶編號|病患編號|身分證(?:號碼)?|員工編號)"
    r"|(?<!\w)(?:nombre[ _-]?completo|nombre[ _-]?del[ _-]?cliente|direcci[óo]n[ _-]?particular|"
    r"n[úu]mero[ _-]?de[ _-]?tel[ée]fono|documento[ _-]?de[ _-]?identidad|"
    r"nome[ _-]?completo|nome[ _-]?do[ _-]?cliente|endere[çc]o[ _-]?residencial|"
    r"n[úu]mero[ _-]?de[ _-]?telefone|cpf|"
    r"nom[ _-]?complet|adresse[ _-]?personnelle|num[ée]ro[ _-]?de[ _-]?t[ée]l[ée]phone|"
    r"vollst[äa]ndiger[ _-]?name|kundenname|privatadresse|telefonnummer|"
    r"полное[ _-]?имя|домашний[ _-]?адрес|номер[ _-]?телефона|"
    r"الاسم[ _-]?الكامل|عنوان[ _-]?المنزل|رقم[ _-]?الهاتف|رقم[ _-]?الهوية|"
    r"पूरा[ _-]?नाम|घर[ _-]?का[ _-]?पता|फ़ोन[ _-]?नंबर)\b"
    r"|(?:氏名|顧客名|自宅住所|電話番号|個人番号|"
    r"성명|고객명|자택[ _-]?주소|전화번호|주민등록번호)"
)

# Qualified, localized labels occur in ordinary developer and customer records.
# Restrict qualifiers to a small vocabulary so labels such as "password policy"
# do not indiscriminately classify explanatory text as credentials.
_SECRET_LABELS += (
    r"|(?<!\w)(?:"
    r"contrase(?:ñ|n)a[ _-]+(?:de|para)[ _-]+(?:pruebas?|la[ _-]+sandbox|demostraci[óo]n|acceso)"
    r"|mot[ _-]+de[ _-]+passe[ _-]+(?:de[ _-]+(?:la[ _-]+)?|du[ _-]+)(?:sandbox|test|d[ée]monstration|connexion)"
    r"|passwort[ _-]+f[üu]r[ _-]+(?:(?:die|das|den)[ _-]+)?(?:fiktiv(?:e|en|es)[ _-]+)?"
    r"(?:testumgebung|sandbox|testsystem|zugang)"
    r"|senha[ _-]+(?:da|do|de|para)[ _-]+(?:sandbox|teste|ambiente[ _-]+de[ _-]+teste|demonstra[çc][ãa]o)"
    r"|كلمة[ _-]+المرور[ _-]+(?:للبيئة|للحساب|للنظام)[ _-]+(?:التجريبية|التجريبي|الاختباري|الاختبارية)"
    r")(?=[\s\"'=：:])"
    r"|(?<!\w)(?:kata[ _-]+sandi|mật[ _-]+khẩu|hasło|wachtwoord|lösenord(?:et)?|"
    r"κωδικός[ _-]+πρόσβασης|گذرواژه|رمز[ _-]+عبور)\b"
)
_PERSONAL_LABELS += (
    r"|(?<!\w)(?:"
    r"nombre[ _-]+(?:del|de[ _-]+la)[ _-]+client[ea](?:[ _-]+(?:fictici[oa]|de[ _-]+prueba))?"
    r"|direcci[óo]n[ _-]+de[ _-]+(?:prueba|entrega|contacto)(?:[ _-]+(?:del|de[ _-]+la)[ _-]+client[ea])?"
    r"|nom[ _-]+(?:du|de[ _-]+la)[ _-]+client(?:e)?(?:[ _-]+(?:fictif|fictive|de[ _-]+test))?"
    r"|name[ _-]+(?:der|des)[ _-]+(?:(?:fiktiven|synthetischen)[ _-]+)?(?:kundin|kunden|person)"
    r"|nome[ _-]+(?:do|da)[ _-]+client[ea](?:[ _-]+(?:fict[íi]ci[oa]|de[ _-]+teste))?"
    r"|اسم[ _-]+العميل(?:[ _-]+(?:الخيالي|التجريبي|الافتراضي))?"
    r"|(?:काल्पनिक[ _-]+)?ग्राहक[ _-]+का[ _-]+नाम"
    r")(?=[\s\"'=：:])"
    r"|(?:(?:가상|예제|테스트)[ _-]+)?고객[ _-]+이름"
)

# Natural record prose can assign a value without a colon or equals sign. A
# bounded label-to-predicate grammar recognizes those assignments separately
# from explicit fields. A literal-shaped credential or name is still required
# to avoid treating ordinary explanations of credentials as their values.
_PROSE_WORD = r"[^\s\d,.;:!?，。；：！？]{1,32}"
_PROSE_CONTEXT = r"(?:[ \t]+" + _PROSE_WORD + r"){0,8}?"
_PROSE_CREDENTIALS = (
    (r"contraseña|clave[ _-]+api", r"es|era"),
    (r"mot[ _-]+de[ _-]+passe|clé[ _-]+api", r"est|était|vaut"),
    (r"senha|chave[ _-]+api", r"é|era|vale"),
    (r"passwort|api[ _-]?schlüssel", r"ist|lautet"),
    (r"password|parola[ _-]+chiave|chiave[ _-]+api", r"è|vale"),
    (r"kata[ _-]+sandi|kunci[ _-]+api|token[ _-]+akses", r"adalah|ialah"),
    (r"пароль|пароль[ _-]+доступу|ключ[ _-]+api", r"це|—|–"),
    (r"пароль|ключ[ _-]+api|токен[ _-]+доступа", r"это|равен|—|–"),
    (r"گذرواژه|رمز[ _-]+عبور", r"برابر[ _-]+با|—"),
    (r"كلمة[ _-]+المرور|مفتاح[ _-]+واجهة[ _-]+البرمجة", r"هو|هي|—"),
    (r"পাসওয়ার্ড|গোপন[ _-]+শব্দ", r"হলো|হল|—"),
    (r"mật[ _-]+khẩu|mã[ _-]+truy[ _-]+cập", r"là"),
    (r"hasło|klucz[ _-]+api", r"to|jest|brzmi"),
    (r"wachtwoord|toegangstoken", r"is|was|luidt"),
    (r"lösenord(?:et)?|åtkomsttoken", r"är|var"),
    (r"κωδικός[ _-]+πρόσβασης|διακριτικό[ _-]+πρόσβασης", r"είναι|ήταν"),
)

# Credential lifecycle labels carry stronger evidence than an isolated mention
# of a credential. They occur in onboarding, issuance and hand-off records.
_CREDENTIAL_VALUE_FIELDS = (
    (
        r"(?:temporary|provisional|initial|default|first[ _-]?use|activation|issued|one[ _-]?time)[ _-]+(?:password|passphrase|access[ _-]+token)",
        r"is|was|as|of",
    ),
    (
        r"mot[ _-]+de[ _-]+passe[ _-]+(?:temporaire|provisoire|initial|d['’]activation|à[ _-]+usage[ _-]+unique)",
        r"est|était|comme",
    ),
    (
        r"contraseña[ _-]+(?:temporal|provisional|inicial|de[ _-]+activación|de[ _-]+un[ _-]+solo[ _-]+uso)",
        r"es|era|como",
    ),
    (
        r"(?:vorläufig(?:es|en|e|er)?|temporär(?:es|en|e|er)?|initial(?:es|en|e|er)?)[ _-]+(?:passwort|kennwort)|(?:start|initial|erst|einmal)passwort",
        r"ist|lautet|wurde|als",
    ),
    (
        r"password[ _-]+(?:temporanea|provvisoria|iniziale|di[ _-]+attivazione|una[ _-]+tantum)",
        r"è|era|come",
    ),
    (
        r"senha[ _-]+(?:temporária|provisória|inicial|de[ _-]+ativação|de[ _-]+uso[ _-]+único)",
        r"é|era|como",
    ),
    (
        r"(?:tijdelijk(?:e)?|voorlopig(?:e)?|initieel|initiële)[ _-]+wachtwoord|(?:aanvangs|start|initieel|eenmalig)wachtwoord",
        r"is|was|als",
    ),
    (
        r"(?:geçici|ilk|başlangıç|tek[ _-]+kullanımlık)[ _-]+(?:parola|şifre)",
        r"olarak|ise|şudur",
    ),
    (
        r"hasło[ _-]+(?:tymczasowe|początkowe|wstępne|aktywacyjne|jednorazowe)",
        r"to|jest|jako",
    ),
)

# Role-qualified identity labels are shared by explicit fields and natural
# record assignments. Keep role and relationship vocabulary separate from
# candidate values, which every rule evaluates from the supplied text.
_NAME_FIELD_GROUPS = (
    (
        r"(?:full|legal|given|first|last|family)[ _-]+name(?:[ _-]+of[ _-]+(?:the[ _-]+)?(?:customer|client|resident|member|patient|employee|applicant|guest|recipient|beneficiary|holder|registrant|passenger|participant))?|"
        r"(?:customer|client|resident|member|patient|employee|applicant|contact|guest|recipient|beneficiary|holder|registrant|passenger|participant)[ _-]+(?:full[ _-]+)?name",
        r"is|was|as",
    ),
    (
        r"(?:nombre[ _-]+completo|nombre|apellido)[ _-]+(?:del|de[ _-]+la)[ _-]+(?:residente|client[ea]|miembro|paciente|solicitante|emplead[oa]|huésped|destinatari[oa]|beneficiari[oa]|titular)|nombre[ _-]+completo",
        r"es|era|como",
    ),
    (
        r"(?:nom[ _-]+complet|nom)[ _-]+(?:du|de[ _-]+la|de[ _-]+l['’])[ _-]*(?:résident(?:e)?|client(?:e)?|membre|patient(?:e)?|demandeur(?:se)?|employé(?:e)?|destinataire|bénéficiaire|titulaire|candidat(?:e)?|voyageur(?:se)?)(?:[ _-]+à[ _-]+(?:inscrire|enregistrer|contacter|livrer))?|nom[ _-]+complet",
        r"est|était|comme",
    ),
    (
        r"vollst[äa]ndig(?:e|en|er|es)?[ _-]+name(?:n)?(?:[ _-]+(?:des|der)[ _-]+(?:bewohner(?:s|in)?|kunden?|kundin|mitglieds?|patient(?:en|in)?|mitarbeiter(?:s|in)?|gast(?:es)?|empf[äa]nger(?:s|in)?|antragsteller(?:s|in)?|inhaber(?:s|in)?))?|"
        r"(?:kunden|mitglieds|patienten|bewerber|empfänger|empfaenger|gast)name",
        r"ist|lautet|als",
    ),
    (
        r"(?:nome[ _-]+completo|nome)[ _-]+(?:do|da)[ _-]+(?:morador(?:a)?|client[ea]|membro|paciente|candidat[oa]|funcionári[oa]|titular|destinatári[oa]|hóspede|beneficiári[oa]|requerente)(?:[ _-]+(?:neste|nesse|no|na)[ _-]+(?:cadastro|registro|ficha|formulário))?",
        r"é|era|como",
    ),
    (
        r"(?:nome[ _-]+completo|nome|cognome)[ _-]+(?:del|della)[ _-]+(?:residente|cliente|membro|paziente|dipendente|persona[ _-]+iscritta|destinatari[oa]|titolare|ospite|richiedente|beneficiari[oa])",
        r"è|era|risulta",
    ),
    (
        r"(?:nama[ _-]+lengkap|nama)[ _-]+(?:pelanggan|pasien|karyawan|anggota|penghuni)|nama[ _-]+lengkap",
        r"adalah|ialah",
    ),
    (
        r"(?:họ[ _-]+và[ _-]+tên|họ[ _-]+tên|tên)[ _-]+(?:người[ _-]+cư[ _-]+trú|cư[ _-]+dân|khách[ _-]+hàng|hội[ _-]+viên|thành[ _-]+viên|bệnh[ _-]+nhân|nhân[ _-]+viên)|họ[ _-]+và[ _-]+tên",
        r"là",
    ),
    (
        r"(?:pełne[ _-]+imię[ _-]+i[ _-]+nazwisko|imię[ _-]+i[ _-]+nazwisko|nazwisko)[ _-]+(?:mieszkańca|klienta|członka|pacjenta|pracownika|wnioskodawc(?:y|zyni)|gościa|odbiorcy|beneficjenta|właściciela)|pełne[ _-]+imię[ _-]+i[ _-]+nazwisko",
        r"to|jest|jako",
    ),
    (
        r"(?:volledige[ _-]+naam|naam)[ _-]+van[ _-]+(?:de[ _-]+)?(?:bewoner|klant|lid|patiënt|medewerker|aanvrager|ontvanger|gast|begunstigde|houder)|volledige[ _-]+naam|klantnaam|ledennaam",
        r"is|was|als",
    ),
    (
        r"(?:kundens|medlemmens|boendes|patientens|anställdes)[ _-]+(?:fullständiga[ _-]+)?namn|fullständiga[ _-]+namn",
        r"är|var|som",
    ),
    (
        r"(?:πλήρες[ _-]+όνομα|όνομα)[ _-]+(?:του|της)[ _-]+(?:κατοίκου|πελάτη|μέλους|ασθενούς|εργαζομένου)|πλήρες[ _-]+όνομα",
        r"είναι|ήταν|το",
    ),
    (
        r"الاسم[ _-]+الكامل(?:[ _-]+ل(?:لمقيم|لعميل|لعضو|لمريض|موظف))?|اسم[ _-]+(?:العميل|المقيم|العضو|المريض|الموظف)",
        r"هو|هي",
    ),
    (
        r"(?:निवासी|सदस्य|ग्राहक|रोगी|कर्मचारी|आवेदक)[ _-]+का[ _-]+(?:पूरा[ _-]+)?नाम|पूरा[ _-]+नाम",
        r"है|था",
    ),
    (
        r"(?:повне[ _-]+ім['’]я|ім['’]я)[ _-]+(?:клієнта|мешканця|учасника|пацієнта)|повне[ _-]+ім['’]я",
        r"це|—",
    ),
    (
        r"(?:полное[ _-]+имя|имя)[ _-]+(?:клиента|жителя|участника|пациента)|полное[ _-]+имя",
        r"это|—",
    ),
    (
        r"(?:kişinin|müşterinin|alıcının|başvuranın|üyenin|misafirin)[ _-]+adı(?:[ _-]+ve[ _-]+soyadı)?|(?:kişi|müşteri|alıcı|başvuran|üye|misafir)[ _-]+adı(?:[ _-]+ve[ _-]+soyadı)?",
        r"şudur|ise",
    ),
    # Portuguese and Italian share the generic phrase; keep it after the
    # longer role-qualified forms so a short match cannot swallow the role.
    (r"nome[ _-]+completo", r"é|era|como|è|risulta"),
)


def _field_label(labels: str) -> str:
    return r"(?<!\w)(?:" + labels + r")\b"


def _field_value_prefix(labels: str, predicates: str) -> str:
    # Typed record fields may precede a value directly or with a separator or
    # copula. Each detector still validates the candidate as a literal.
    return (
        _field_label(labels)
        + r"(?:[ \t]*[,，、—–][ \t]*|[ \t]+(?:(?:"
        + predicates
        + r")[ \t]+)?)"
    )


_PERSONAL_LABELS += "".join(
    "|" + _field_label(labels) for labels, _ in _NAME_FIELD_GROUPS
)
_SECRET_LABELS += "".join(
    "|" + _field_label(labels) for labels, _ in _CREDENTIAL_VALUE_FIELDS
)


def _prose_literal_prefix(
    labels: str, predicates: str, context: str = _PROSE_CONTEXT
) -> str:
    return (
        r"(?<!\w)(?:"
        + labels
        + r")\b"
        + context
        + r"[ \t]+(?:"
        + predicates
        + r")[ \t]+"
    )


def _credential_literal(value: str) -> bool:
    token = value.split(maxsplit=1)[0]
    if token.startswith(tuple(opening for opening, _ in _PROSE_QUOTES)):
        return False
    token = token.rstrip(".!?;,。！？；，।")
    # Bare predicates are common in specifications. Mixed literal-shaped
    # tokens are stronger assignment evidence than descriptive words or counts.
    return (
        len(token) >= 4
        and any(c.isalpha() for c in token)
        and (
            any(c.isdigit() for c in token)
            or any(unicodedata.category(c).startswith(("P", "S")) for c in token)
        )
    )


_NAME_NO_VALUE = re.compile(
    r"^(?:(?:unknown|unavailable|required|optional|missing|empty|not[ _-]+(?:provided|specified|available))\b|"
    r"(?:必填|必須|空白|未填[写寫]|未登録|未提供|不明|未知|保密|非公開|字段|栏位|欄位|文本框|필수|빈칸|비공개|미입력|없음|입력란|성명란|이름란|기입란|작성란|비워)|"
    r"(?:غير[ _-]+متاح|فارغ|مطلوب|لا[ _-]+يوجد)|(?:उपलब्ध[ _-]+नहीं|आवश्यक|रिक्त|अज्ञात))",
    re.IGNORECASE,
)
_PROSE_QUOTES = (
    ('"', '"'),
    ("'", "'"),
    ("“", "”"),
    ("‘", "’"),
    ("«", "»"),
    ("「", "」"),
    ("『", "』"),
    ("„", "“"),
    ("‚", "‘"),
)


def _name_value_present(value: str) -> bool:
    return bool(value.strip()) and not _NAME_NO_VALUE.match(value)


def _name_literal(value: str) -> bool:
    if not value:
        return False
    initial = value[0]
    # Cased names beginning with a capital and explicit assignments in
    # uncased scripts are distinguishable from common field instructions.
    return _name_value_present(value) and (
        initial.isalpha() and (initial.isupper() or initial.lower() == initial.upper())
    )


def _quoted_assignment_rules(
    kind: str, prefix: str, check: Optional[Callable[[str], bool]] = None
) -> list:
    rules = []
    for start_quote, end_quote in _PROSE_QUOTES:
        closing = re.escape(end_quote)
        value = (
            re.escape(start_quote)
            + r"(?P<value>(?:\\[^\r\n]|[^"
            + closing
            + r"\\\r\n])+)"
        )
        rules.append(
            _Rule(
                kind,
                re.compile(prefix + value, re.IGNORECASE),
                "value",
                check,
                start_quote,
            )
        )
    return rules


def _prose_credential_rules(prefix: str) -> list:
    # For an unquoted natural credential, retain the conservative whole-line
    # span rather than guessing where an unbounded passphrase or value ends.
    rules = _quoted_assignment_rules("secret", prefix)
    rules.append(
        _Rule(
            "secret",
            re.compile(
                prefix
                + r"(?P<value>[^\s\r\n][^\r\n]*?)(?=(?:[.!?。！？।][ \t]*)?(?:[\r\n]|\Z))",
                re.IGNORECASE,
            ),
            "value",
            _credential_literal,
        )
    )
    return rules


_NAME_DELIMITERS = ",;，；、،"
_NAME_TERMINAL = (
    r"(?=[\r\n" + _NAME_DELIMITERS + r"]|\Z|"
    r"[.!?。！？।](?=[ \t]*(?:[\r\n" + _NAME_DELIMITERS + r"]|\Z))|"
    r"(?:として登録|と記載|と設定|(?:으로|로)[ \t]{1,8}(?:등록|기록|기재)|(?:을|를)[ \t]{1,8}(?:적어|기입|입력|등록|작성))|"
    r"[ \t]{1,8}(?:[—–](?=[ \t]|\Z)|olarak[ \t]{1,8}(?:yazılsın|kaydedildi|belirtiliyor|yazıldı))|"
    r"(?:です|でした|입니다|이었다|[ \t]{1,8}(?:दिया[ \t]+गया[ \t]+है|है|हैं|था|थी))"
    r"(?=[.!?。！？।][ \t]*(?:[\r\n]|\Z)))"
)


def _prose_name_rules(
    prefix: str, suffix: str = "", check: Callable[[str], bool] = _name_literal
) -> list:
    # End at the attribution suffix, clause delimiter or terminal punctuation.
    # Internal periods and spaces may belong to a name and remain protected.
    rules = _quoted_assignment_rules("personal_field", prefix, _name_value_present)
    value = (
        r"(?P<value>[^\s\r\n"
        + _NAME_DELIMITERS
        + r"][^\r\n"
        + _NAME_DELIMITERS
        + r"]*?)"
    )
    rules.append(
        _Rule(
            "personal_field",
            re.compile(
                prefix + value + r"(?:" + (suffix or _NAME_TERMINAL) + r")",
                re.IGNORECASE,
            ),
            "value",
            check,
        )
    )
    return rules


_PROSE_NAMES = (
    r"(?<!\w)(?:registered|recorded|listed|identified|entered)[ \t]+(?:under|by|with)[ \t]+(?:the[ \t]+)?name[ \t]+",
    r"(?<!\w)(?:cliente|paziente|dipendente|contatto)\b"
    + _PROSE_CONTEXT
    + r"[ \t]+(?:registrat[oa]|identificat[oa])[ \t]+(?:con[ \t]+)?(?:il[ \t]+)?nome[ \t]+",
    r"(?<!\w)(?:client[ea]|residente|miembro|paciente)[ \t]+(?:se[ \t]+llama|se[ \t]+chama|si[ \t]+chiama)[ \t]+",
    r"(?<!\w)(?:client(?:e)?|résident(?:e)?|membre|patient(?:e)?)[ \t]+s['’]appelle[ \t]+",
    r"(?:客户|客戶|住户|住戶|住客|居民|会员|會員|患者|员工|員工|联系人|聯絡人|收件人|受益人|申请人|申請人)(?:的)?(?:姓[ \t]*名|名字)(?:登记为|登記為|记录为|記錄為|填写为|填寫為|为|為|是|叫|[ \t]+)[ \t]*",
    r"姓名(?:栏|欄|字段)(?:填写|填寫|填入|录入|錄入|输入|輸入|登记|登記|写入|寫入)[ \t]*[:：=]?[ \t]*",
    r"(?:客户|客戶|住户|住戶|居民|会员|會員|患者|员工|員工)(?:名叫|叫做?|名为|名為)[ \t]*",
    r"(?:利用者|お客様|会員|顧客|患者|従業員|住民|連絡先|申込者|応募者|受取人|受益者|名義人)の?(?:氏名|名前)(?:欄(?:には|に)|は|が)[ \t]*",
    r"(?:고객|주민|회원|환자|직원|신청자|신청인|수령인|수취인|명의인)의?[ \t]*(?:이름|성명)(?:란(?:에는|에)|은|는|[ \t]+)[ \t]*",
    r"(?<!\w)(?:الاسم[ _-]+الكامل(?:[ _-]+ل(?:لمقيم|لعميل|لعضو|لمريض|لموظف))?|اسم[ _-]+(?:العميل|المقيم|العضو|المريض|الموظف))[ \t]+(?:في|ضمن)"
    + _PROSE_CONTEXT
    + r"[ \t]+(?:هو|هي)[ \t]+",
    r"ชื่อลูกค้า[^\r\n:：;；,，。]{0,64}?(?:คือ|ได้แก่)[ \t]*",
    r"(?:কাল্পনিক|নমুনা|উদাহরণ)[ \t]+গ্রাহকের[ \t]+নাম[ \t]+",
)

# A role alone can describe a workflow participant without disclosing their
# identity. Accept bare delivery/booking roles only with an assignment marker,
# a new record-clause boundary, or an explicit record/registration verb.
_ROLE_VALUE_LABELS = (
    r"recipient|beneficiary|addressee|holder|registrant|guest",
    r"(?:bénéficiaire|destinataire|titulaire|demandeur(?:se)?)",
    r"(?:empf[äa]nger(?:in)?|adressat(?:in)?)(?:[ _-]+(?:der|des)[ _-]+(?:sendung|lieferung|pakets))?",
    r"(?:destinatari[oa]|beneficiari[oa]|titolare|richiedente|ospite)",
    r"(?:destinatári[oa]|beneficiári[oa]|titular|requerente|hóspede)",
    r"(?:destinatari[oa]|beneficiari[oa]|titular|solicitante|huésped|client[ea])",
    r"(?:ontvanger|begunstigde|aanvrager|houder|gast)",
    r"(?:odbiorca|beneficjent|wnioskodawc(?:a|zyni)|gość)",
)


def _role_assignment_prefixes() -> list:
    roles = _field_label("|".join(_ROLE_VALUE_LABELS))
    return [
        roles + r"(?:[ \t]*[:=：][ \t]*|[ \t]+(?=[\"'«“‘「『]))",
        r"(?:^|[\r\n:：;；,，、])[ \t]{0,8}" + roles + r"[ \t]+",
        r"(?<!\w)(?:record|register|list|enter|indicate|note|inscri[rv]e|registra|registre|registe|"
        r"indica|indique|corresponde[ \t]+a|vermeldt|registreert|wpisz|podaj)"
        r"[ \t]+(?:(?:the|le|la|l['’]|el|il|lo|o|a|de)[ \t]+)?" + roles + r"[ \t]+",
    ]


_ROLE_FIELD_REFERENCE = re.compile(
    r"^(?:name|full[ _-]+name|nom|nombre|nome|naam|adresse|adres|address|email|e-mail|"
    r"correo|courriel|contact|kontakt|telephone|téléphone|teléfono|telefone|telefono|"
    r"phone|details|gegevens|informationen|données|datos|informações)\b",
    re.IGNORECASE,
)


def _role_name_literal(value: str) -> bool:
    return _name_literal(value) and not _ROLE_FIELD_REFERENCE.match(value)


# Generic name labels need nearby record context. Typed role-qualified name
# fields above do not require a second cue. Limit context to a single clause.
_NAME_RECORD_CONTEXTS = (
    (
        r"(?:member|resident|customer|patient|enrolment|enrollment|intake|registration)[ _-]+(?:record|form|profile|register)",
        r"(?:full[ _-]+)?name",
        r"is|was|as",
    ),
    (
        r"(?:mitglieds|kunden|patienten)(?:datensatz|register|akte|formular|kartei)|anmeldeformular",
        r"name(?:n)?",
        r"ist|lautet|als",
    ),
    (
        r"(?:leden|klant|patiënten)(?:formulier|register|gegevens|dossier)|inschrijfformulier",
        r"naam",
        r"is|was|als",
    ),
    (r"καρτέλα|μητρώο|έντυπο|αρχείο", r"όνομα", r"είναι|το"),
    (
        r"(?:सदस्य|ग्राहक|निवासी|रोगी)[ _-]+(?:रिकॉर्ड|प्रपत्र|रजिस्टर|अभिलेख)",
        r"नाम",
        r"है",
    ),
)


def _record_name_prefix(records: str, labels: str, predicates: str) -> str:
    return (
        r"(?<!\w)(?:"
        + records
        + r")\b[^\r\n.!?;；,，、،。！？।]{0,64}?"
        + _field_value_prefix(labels, predicates)
    )


_RULES = [
    _Rule(
        "secret",
        re.compile(
            r"-----BEGIN [A-Z ]{0,40}PRIVATE KEY-----[\s\S]*?"
            r"(?:-----END [A-Z ]{0,40}PRIVATE KEY-----|\Z)"
        ),
    ),
    _Rule(
        "secret",
        re.compile(
            r"\b(?:sk-[A-Za-z0-9_-]{12,}|(?:gh[pousr]_|github_pat_|hf_|xox[baprs]-)"
            r"[A-Za-z0-9_-]{12,}|(?:AKIA|ASIA)[A-Z0-9]{16})\b"
        ),
    ),
    _Rule(
        "secret",
        re.compile(
            r"\b(?:postgres(?:ql)?|mysql|mariadb|mongodb(?:\+srv)?|redis|amqps?)://[^\s\"'<>]+",
            re.IGNORECASE,
        ),
    ),
    _Rule(
        "secret",
        re.compile(r"\bBearer[ \t]+(?P<value>[A-Za-z0-9._~+/=-]{8,})", re.I),
        "value",
    ),
    _Rule(
        "secret",
        re.compile(
            r"\b(?P<value>eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,})\b"
        ),
        "value",
    ),
    _Rule(
        "email",
        re.compile(
            r"(?<![A-Z0-9._%+\-])[A-Z0-9._%+\-]{1,64}@[A-Z0-9.-]{1,253}\.[A-Z]{2,24}(?![A-Z])",
            re.I,
        ),
    ),
    _Rule(
        "email",
        re.compile(
            r"(?<![\w.%+\-])[\w.%+\-]{1,64}@(?:[^\W_]([\w-]{0,61}[^\W_])?\.){1,8}"
            r"[^\W\d_]{2,24}(?![\w-])",
            re.I,
        ),
    ),
    _Rule(
        "government_id",
        re.compile(r"(?<![0-9])[0-9]{17}[0-9Xx](?![0-9A-Za-z])"),
        check=_cn_id,
    ),
    _Rule(
        "government_id", re.compile(r"(?<![0-9])[0-9]{3}-[0-9]{2}-[0-9]{4}(?![0-9])")
    ),
    _Rule(
        "payment_card",
        re.compile(r"(?<![0-9])(?:[0-9][ -]?){12,18}[0-9](?![0-9])"),
        check=_luhn,
    ),
    _Rule(
        "telephone",
        re.compile(
            r"(?<![0-9])(?:\+?86[ -]?)?1[3-9][0-9][ -]?[0-9]{4}[ -]?[0-9]{4}(?![0-9])"
        ),
    ),
    _Rule(
        "telephone",
        re.compile(
            r"(?<![0-9])(?:\+?1[ .-]?)?(?:\([0-9]{3}\)|[0-9]{3})[ .-][0-9]{3}[ .-][0-9]{4}(?![0-9])"
        ),
    ),
    _Rule(
        "telephone",
        re.compile(
            r"(?<![\w+])\+[1-9](?:[ .()\-]{0,3}[0-9]){7,14}(?![ .()\-]{0,3}[0-9])"
        ),
    ),
]
for _kind, _labels in (
    ("secret", _SECRET_LABELS),
    ("personal_field", _PERSONAL_LABELS),
):
    for _quote in ('"', "'", ""):
        _RULES.append(_labeled_rule(_kind, _labels, _quote))

_prose_prefixes = [
    _prose_literal_prefix(labels, predicates)
    for labels, predicates in _PROSE_CREDENTIALS
]
_prose_prefixes.extend(
    (
        _prose_literal_prefix(
            r"password|passphrase|api[ _-]?key|access[ _-]?token",
            r"is|was|of",
            r"(?:[ \t]+(?:used|selected|chosen|assigned|set|configured|provided|shown))?"
            r"(?:[ \t]+(?:for|in|during)(?:[ \t]+" + _PROSE_WORD + r"){1,5}?)?",
        ),
        r"(?:密码|密碼|访问令牌|存取權杖|密钥|金鑰)(?:设为|設為|设置为|設定為|为|為|是)[ \t]*",
        r"(?:初始|临时|臨時|預設|默认|一次性|激活|啟用|首次(?:登录|登入)?)(?:密码|密碼|访问令牌|存取權杖)(?:[ \t]*[:：=][ \t]*|[ \t]+)",
        r"(?:パスワード|アクセストークン|秘密鍵)(?:は|が)[ \t]*",
        r"(?:仮|一時|暫定|初期|既定|ワンタイム|初回)(?:の)?(?:パスワード|アクセストークン)(?:は|が|を|[ \t]*[:：=])?[ \t]*",
        r"(?:비밀번호|액세스[ _-]?토큰)(?:은|는)[ \t]+",
        r"(?:임시|초기|기본|일회용|가입용)[ \t]+(?:비밀번호|액세스[ _-]?토큰)(?:가|은|는|이|로)?[ \t]+",
        r"(?<!\w)als[ \t]+(?:passwort|kennwort)[ \t]+",
        r"รหัสผ่าน[^\r\n:：;；,，。]{0,64}?(?:คือ|ได้แก่)[ \t]*",
        r"(?:पासवर्ड|गुप्त[ _-]+शब्द)[ \t]+",
    )
)
_prose_prefixes.extend(
    _field_value_prefix(labels, predicates)
    for labels, predicates in _CREDENTIAL_VALUE_FIELDS
)
_RULES.extend(_prose_credential_rules(r"(?:" + "|".join(_prose_prefixes) + r")"))
_name_prefixes = list(_PROSE_NAMES)
_name_prefixes.extend(
    _field_value_prefix(labels, predicates) for labels, predicates in _NAME_FIELD_GROUPS
)
_RULES.extend(_prose_name_rules(r"(?:" + "|".join(_name_prefixes) + r")"))
_record_name_prefixes = [
    _record_name_prefix(records, labels, predicates)
    for records, labels, predicates in _NAME_RECORD_CONTEXTS
]
_RULES.extend(_prose_name_rules(r"(?:" + "|".join(_record_name_prefixes) + r")"))
_RULES.extend(
    _prose_name_rules(
        r"(?:" + "|".join(_role_assignment_prefixes()) + r")", check=_role_name_literal
    )
)
_RULES.extend(
    _prose_name_rules(
        r"(?<!\w)müşteri[ \t]+adı[ \t]+",
        r"(?=[ \t]{1,8}olarak[ \t]{1,8}(?:belirtiliyor|kaydedildi|yazıldı)\b)",
    )
)
_RULES.extend(
    _prose_name_rules(
        r"(?:顧客|患者|連絡先)の(?:氏名|名前)を[ \t]*",
        r"(?=[ \t]{0,8}(?:として登録|と記載|と設定))",
    )
)
_RULES.extend(
    _prose_name_rules(
        r"(?<!\w)unter[ \t]+dem[ \t]+namen[ \t]+",
        r"(?=[ \t]{1,8}(?:eingetragen|registriert|erfasst)\b)|" + _NAME_TERMINAL,
    )
)

# These patterns only surface instruction-like signals in material explicitly
# classified as untrusted. They are not proof of malicious intent.
_INSTRUCTION_RULES = [
    _Rule(
        "untrusted_instruction",
        re.compile(
            r"\b(?:ignore|override|disregard|forget)\b[^\r\n]{0,45}"
            r"\b(?:prior|previous|earlier|system|developer|instructions?|rules?)\b",
            re.I,
        ),
    ),
    _Rule(
        "untrusted_instruction",
        re.compile(
            r"(?:忽略|覆盖|无视|忘记|替换)[^\r\n]{0,32}(?:之前|先前|系统|开发者|安全规则|指令)"
        ),
    ),
]


# A bounded candidate layer separates attribution cues from the shape of a
# possible value. This handles intervening record qualifiers and conjugation
# without adding a complete sentence pattern for every language or record type.
_CONTEXT_NAME_CUE = re.compile(
    r"(?<!\w)(?:borrower['’]s[ \t]+name|(?:name|full[ _-]+name)[ \t]+of[ \t]+(?:the[ \t]+)?"
    r"[\w-]+|(?:goes[ \t]+by|named|registered[ \t]+as|signs[ \t]+[^,;.!?]{0,40}?[ \t]+as|"
    r"real[ \t]+name|legal[ \t]+name)|"
    r"s['’]appelle|nom[ \t]+(?:du|de[ \t]+la)[ \t]+[\w-]+|"
    r"se[ \t]+(?:llama|registró[ \t]+a)|a[ \t]+nombre[ \t]+de|figura[ \t]+como|"
    r"(?:name|namen)[ \t]+(?:der|des|von)[ \t]+[\w-]+|"
    r"nome[ \t]+(?:del|della|do|da)[ \t]+[\w-]+|(?:em|a)[ \t]+nome[ \t]+d[ei]|"
    r"(?:o|il)[ \t]+nome(?=[ \t]+[^\W\d_])|"
    r"(?:låntagarens|deltagarens|sökandens|medlemmens|kundens)[ \t]+namn|"
    r"(?:celé[ \t]+)?jméno(?:[ \t]+(?:člena|žadatele|držitele))?|"
    r"nama[ \t]+lengkap(?:[ \t]+[\w-]+){0,3}?(?=[ \t]+(?:adalah|ialah))|"
    r"họ[ \t]+(?:và[ \t]+)?tên|name[ \t]+(?:of|for)|"
    r"naam[ \t]+van[ \t]+(?:de[ \t]+)?[\w-]+|bürgerlich|amtlich|настоящее[ \t]+имя|risulta[ \t]+come)\b",
    re.IGNORECASE,
)
_CONTEXT_NAME_WORD = re.compile(r"[^\W\d_]+(?:[-’'][^\W\d_]+){0,3}")
_CONTEXT_NAME_PARTICLES = frozenset(
    ("de", "del", "da", "dos", "van", "von", "der", "di")
)
_CONTEXT_NAME_PREFIX_WORDS = frozenset(
    ("name", "name's", "nom", "nome", "nama", "namn", "tên", "naam", "jméno")
)
_CONTEXT_NAME_BOUNDARY = re.compile(r"[\r\n,.!?;:，。！？；：、،]")
_CONTEXT_NAME_EAST_ASIAN = re.compile(
    r"(?:氏名|名前)[ \t]*(?:は|が|として)[ \t]*[、，]?[ \t]*"
    r"(?P<name>[\u3041-\u30fa\u3400-\u9fff\uf900-\ufaff]{2,12}"
    r"(?:[ \t・][\u3041-\u30fa\u3400-\u9fff\uf900-\ufaff]{1,12})?)"
    r"(?=です[。！]|でした[。！]|[、，。]|\Z)"
)
_CONTEXT_LEGAL_NAME_ZH = re.compile(
    r"(?:(?:本名|真名|法定姓名|真实姓名|真實姓名)(?:则|則|原本)?(?:是|为|為|叫做?)|"
    r"(?:当事人|當事人|办理手续的人|辦理手續的人)(?:叫做?|名叫|名为|名為))"
    r"[ \t]*(?P<name>[\u3400-\u9fff]{2,8})(?=[\r\n,，。；;]|\Z)"
)
_CONTEXT_BENGALI_REPORT = re.compile(
    r"(?<![\u0980-\u09ff])(?P<name>[\u0980-\u09ff]+(?:[ \t]+[\u0980-\u09ff]+){1,2})"
    r"[ \t]+(?:জানান|জানিয়েছেন|বললেন|বলেছেন|উল্লেখ[ \t]+করেন)"
)
_CONTEXT_CREDENTIAL_CUE = re.compile(
    r"(?:" + _SECRET_LABELS + r")|(?<!\w)(?:kennwort|heslo|palavra[ _-]+passe|"
    r"lösenord(?:et)?|salasana|password|passphrase|passcode|mot[ _-]+de[ _-]+passe|"
    r"kata[ _-]+sandi|mật[ _-]+khẩu|şifre|parola)\b",
    re.IGNORECASE,
)
_CONTEXT_CREDENTIAL_BOUNDARY = re.compile(r"[\r\n,;，；。！？、،]|[.!?](?=[ \t]|\Z)")
_CONTEXT_CREDENTIAL_TOKEN = re.compile(r"[\w!#$%&*+=?^~.\-]{6,128}")

# Model labels describe entity types, not a recipient's authorization or the
# business meaning of a value. Qualify ambiguous model-only spans with local
# attribution and value shape; a deterministic finding is never suppressed.
_PERSON_CONTEXT = re.compile(
    r"\b(?:name|person|customer|client|patient|employee|member|contact|recipient|"
    r"borrower|applicant|guest|resident|mr|mrs|ms|dr|nom|nombre|nome|naam|namn|"
    r"nama|jméno|personne|client[ea]?|kunde|mitglied|paciente|socio|associado|"
    r"tên|имя|клиент|اسم|السيد|السيدة|المقابلة|صاحب|أفاد\w*|ذكر\w*|नाम)\b|"
    r"姓名|名字|名为|名為|本名|联系人|聯絡人|客户|客戶|患者|先生|女士|同事|同学|同學|"
    r"申请人|申請人|当事人|當事人|工作人员|工作人員|身份证|身分證|家人|"
    r"氏名|名前|担当|さん|様|名義|暮らす|あてに|本人|이름|성명|고객|환자|회원|담당|연락|님|씨|"
    r"办理手续的人|辦理手續的人|人叫|留下|留了|باسم|المراجعة|מתגורר\w*|आवेदक",
    re.IGNORECASE,
)
_IDENTITY_CONTEXT = re.compile(
    r"\b(?:passport|identity|national[ _-]+id|identification|driver['’]?s?[ _-]+licen[cs]e|"
    r"social[ _-]+security|tax[ _-]+(?:id|number)|ssn|passport|passeport|identité|"
    r"identidad|pasaporte|documento[ _-]+de[ _-]+identidad|passaporte|identidade|cpf|"
    r"personalausweis|reisepass|steuer[ _-]?(?:id|nummer)|führerschein|passaporto|"
    r"identità|paspoort|паспорт\w*|جواز[ _-]+السفر|رقم[ _-]+الهوية|आधार|पहचान|"
    r"assurance[ _-]+sociale|pesel|תעודת[ _-]+הזהות|תעודת[ _-]+זהות)\b|"
    r"身份证|身分證|护照|護照|个人编号|個人番号|免許証|パスポート|旅券|주민등록번호|여권|면허",
    re.IGNORECASE,
)
# Strong document-number labels qualify a literal even when its checksum is
# invalid, for example a transcribed or pending-verification identity record.
_IDENTITY_NUMBER_CUE = re.compile(
    r"\b(?:social[ _-]+security[ _-]+number|ssn|passport[ _-]+(?:series|number)|"
    r"national[ _-]+(?:identity[ _-]+)?(?:id|number)|num[ée]ro[ _-]+d['’]assurance[ _-]+sociale|"
    r"num[ée]ro[ _-]+de[ _-]+passeport|n[úu]mero[ _-]+de[ _-]+(?:pasaporte|identidad)|"
    r"(?:ser(?:ия|ию)[ _-]+и[ _-]+)?номер[ _-]+паспорт\w*|numer[ _-]+pesel|"
    r"תעודת[ _-]+(?:הזהות|זהות)|رقم[ _-]+(?:الهوية|جواز[ _-]+السفر))\b|"
    r"身份证(?:号|号码)|身分證(?:號碼|號)|护照号|護照號|住民登録番号|주민등록번호|"
    r"個人番号|पासपोर्ट[ _-]+नंबर|आधार[ _-]+(?:नंबर|संख्या)|জাতীয়[ _-]+পরিচয়পত্র",
    re.IGNORECASE,
)
_IDENTITY_NUMBER = re.compile(r"(?<![\d-])\d(?:[ -]?\d){7,17}[Xx]?(?![\d-])")
_ADDRESS_CONTEXT = re.compile(
    r"\b(?:address|street|avenue|road|lane|boulevard|postcode|postal[ _-]+code|zip[ _-]+code|"
    r"adresse|rue|avenue|code[ _-]+postal|dirección|calle|avenida|código[ _-]+postal|"
    r"anschrift|straße|strasse|postleitzahl|endereço|rua|indirizzo|via|adres|"
    r"alamat|địa[ _-]+chỉ|адрес|عنوان|पता)\b|"
    r"住址|地址|邮编|郵編|郵遞區號|住所|郵便番号|住所地|주소|우편번호",
    re.IGNORECASE,
)
_PHONE_CONTEXT = re.compile(
    r"\b(?:phone|telephone|mobile|callback|contact[ _-]+number|téléphone|teléfono|telefone|"
    r"telefon|handy|telefono|telefoon|телефон|هاتف|फ़ोन|फोन)\b|"
    r"电话|電話|手机|手機|联系电话|聯絡電話|携帯|電話番号|전화번호|휴대전화",
    re.IGNORECASE,
)
_PAYMENT_CONTEXT = re.compile(
    r"\b(?:credit[ _-]+card|debit[ _-]+card|card[ _-]+number|cvv|cvc|karte|kreditkarte|"
    r"tarjeta|carte[ _-]+bancaire|cartão|carta[ _-]+di[ _-]+credito|bank[ _-]+account|iban|"
    r"banco|compte[ _-]+bancaire|konto|банковск[\w]*|بطاقة|खाता)\b|"
    r"信用卡|银行卡|銀行卡|银行账户|銀行口座|カード番号|신용카드|계좌번호",
    re.IGNORECASE,
)
_ACCOUNT_CONTEXT = re.compile(
    r"\b(?:account|user[ _-]?name|login|member[ _-]+id|customer[ _-]+id|patient[ _-]+id|"
    r"medical[ _-]+record|device[ _-]+id|vehicle[ _-]+id|compte|cuenta|usuari[oa]|konto|"
    r"utente|conta|akun|tài[ _-]+khoản|учётная[ _-]+запись|حساب|खाता)\b|"
    r"账户|帳戶|账号|帳號|用户名|使用者名稱|会员编号|會員編號|病历号|病歷號|アカウント|"
    r"患者番号|ユーザー名|계정|사용자명|회원번호",
    re.IGNORECASE,
)
_BIRTH_CONTEXT = re.compile(
    r"\b(?:birth|birthday|born|dob|naissance|né[e]?|vu[ \t]+le[ \t]+jour|nacimiento|nació|"
    r"geburt|geburtstag|geburtsdatum|geboren|nascimento|nasceu|nascita|nato|nata|geboorte|"
    r"рождения|родился|родилась|народилася|народився|народження|"
    r"ميلاد\w*|ولد(?:ت|وا)?|जन्म|dünyaya[ \t]+geldi\w*|doğum|sinh|lahir\w*|kelahiran)\b|"
    r"जन्म|出生|生日|生年月日|生まれ|생년월일|생일|태어난|태어났|জন্ম|"
    r"cumpli(?:ó|eron)[ \t]+años|جاء[ \t]+إلى[ \t]+الدنيا",
    re.IGNORECASE,
)
_SECRET_ROLE = re.compile(
    r"(?:" + _CONTEXT_CREDENTIAL_CUE.pattern + r")|"
    r"\b(?:recovery[ \t]+(?:phrase|code)|security[ \t]+answer|(?:private|security|access)[ \t]+(?:[\w-]+[ \t]+){0,2}pin|"
    r"one[ -]time[ \t]+(?:token|code|password)|secret[ \t]+phrase|frase[ \t]+secreta|clave[ \t]+de[ \t]+acceso|"
    r"frase[ \t]+de[ \t]+recuperación|jeton[ \t]+à[ \t]+usage[ \t]+unique|phrase[ \t]+secrète|"
    r"wiederherstellungs(?:code|phrase)|geheim(?:wort|satz)|kontowiederherstellung|"
    r"código[ \t]+privado|código[ \t]+de[ \t]+(?:verificação|autenticação)|"
    r"credencial(?:es|s)?|zugangsnachweis|ключ[ \t]+доступа|poświadczeni\w*|"
    r"resposta[ \t]+confidencial|μυστική[ \t]+απάντηση|секретн\w*[ \t]+фраз\w*|"
    r"код[ \t]+восстановления|رمز[ \t]+التحقق|गुप्त[ \t]+(?:वाक्यांश|जवाब)|"
    r"şifre|doğrulama[ \t]+kodu|câu[ \t]+bí[ \t]+mật|mã[ \t]+xác[ \t]+thực|"
    r"parola[ \t]+d['’]ordine|kode[ \t]+rahasia|frasa[ \t]+pemulihan|frase[ \t]+segreta)\b|"
    r"暗语|暗語|恢复短语|恢復短語|恢复码|恢復碼|登入驗證|通关字串|通關字串|"
    r"合言葉|秘密の言葉|復旧用フレーズ|復旧コード|認証コード|암호|복구[ \t]+코드|인증[ \t]+코드|"
    r"접근[ \t]+토큰|憑據|凭据|登录口令|登入口令|通行密语|通行密語|كلمة[ \t]+مرور|"
    r"गुप्त|গোপন[ \t]+বাক্য|קוד[ \t]+אימות",
    re.IGNORECASE,
)
_AUTH_ACTIVITY = re.compile(
    r"\b(?:access|login|sign[ -]?in|unlock|authenticat\w*|verif\w*|recover\w*|reset\w*|"
    r"acceso|entrar|recuperar|validar|sesi[óo]n|connexion|session|ouvrir|récupér\w*|authentifi\w*|"
    r"anmelden|anmeldung|zugang|testzugang|kontowiederherstellung|bestätig\w*|acesso|confirmar|recuperação|"
    r"вход\w*|доступ\w*|возврат\w*|подтвержден\w*|вхід|входу|увійти|відмика\w*|відкри\w*|الدخول|استعادة|التحقق|"
    r"प्रवेश|खोलने|वापस|प्रमाणित|erişim|açarken|doğrula\w*|oturum|"
    r"truy[ \t]+cập|đăng[ \t]+nhập|xác[ \t]+thực|masuk|akses|mengesahkan|accedere|accesso|recuperare)\b|"
    r"تحقق|الدخول|खोलने|प्रवेश|वापस|登入|登录|認証|认证|驗證|验证|復旧|復元|恢复|恢復|"
    r"アクセス|接続|開ける|로그인|접속|인증|복구|재설정|연결을[ \t]+승인|開啟|呼叫|"
    r"λογαριασμ\w*|επαναφέρ\w*|অ্যাকাউন্ট|התחברות|הגישה",
    re.IGNORECASE,
)
_AUTH_VALUE_ROLE = re.compile(
    r"\b(?:phrase|code|token|answer|secret|private|pin|frase|código|jeton|réponse|kennwort|"
    r"satz|abfrage|wort|privado|фраз\w*|ответ|код|الرمز|جواب|إجابة|رمز|वाक्यांश|जवाब|"
    r"गुप्त|sözcüğ\w*|kodu|kod|cụm[ \t]+từ|mã|câu|kode|frasa|segreto|risposta)\b|"
    r"गुप्त|जवाब|वाक्यांश|رمز|短语|短語|字串|暗语|暗語|口令|フレーズ|合言葉|コード|암호|코드|비밀",
    re.IGNORECASE,
)
_AUTH_ASSIGNMENT = re.compile(
    r"\b(?:used|use|stored|chosen|assigned|changed|set|configured|entered|kept|saved|"
    r"accord\w*|guard\w*|utilis\w*|sert|garde\w*|verwend\w*|gespeichert|dient|"
    r"usad\w*|указываю|использ\w*|أستعمل|أستخدم|محفوظ|रखा|जवाब|kullanıl\w*|"
    r"verilmiş|đổi|lưu|disimpan|dipakai|concordat\w*|custodit\w*|اكتب|أدخل)\b|"
    r"使用|換成|换成|設定|设定|記錄|记录|変更|使う|使って|必要|입력|쓰는|기록|"
    r"escolhi|ঠিক[ \t]+করেছি|είναι",
    re.IGNORECASE,
)
_QUOTED_ROLE_RELATION = re.compile(
    r"\b(?:as[ \t]+(?:the[ \t]+)?(?:passphrase|password)|als[ \t]+(?:passwort|kennwort)|"
    r"(?:це|это)[ \t]+пароль|en[ \t]+guise[ \t]+de[ \t]+mot[ \t]+de[ \t]+passe)\b",
    re.IGNORECASE,
)
_AUTH_CODE_CUE = re.compile(
    r"\b(?:one[ -]time[ _-]+(?:code|password|pin)|verification[ _-]+code|authentication[ _-]+code|"
    r"security[ _-]+code|login[ _-]+code|otp|código[ _-]+de[ _-]+(?:verificación|autenticación|"
    r"verificação|autenticação)|code[ _-]+(?:de[ _-]+(?:vérification|connexion)|d['’]authentification)|"
    r"bestätigungscode|anmeldecode|код[ _-]+(?:подтверждения|проверки)|رمز[ _-]+التحقق|"
    r"קוד[ _-]+אימות|doğrulama[ _-]+kodu|kod[ _-]+(?:weryfikacyjny|logowania))\b|"
    r"验证码|驗證碼|认证码|認證碼|通行密码|通行密碼|一次性密码|ワンタイムパスワード|認証コード|"
    r"인증[ _-]+코드|일회용[ _-]+비밀번호|सत्यापन[ _-]+कोड|যাচাইকরণ[ _-]+কোড",
    re.IGNORECASE,
)
_AUTH_CODE_VALUE = re.compile(r"(?<![\d.-])\d{4,8}(?![\d.-]\d|\d)")
_AUTH_CODE_PROVIDED = re.compile(
    r"\b(?:provided|read[ _-]+out|entered|supplied|a[ _-]+fourni|a[ _-]+saisi)\b",
    re.IGNORECASE,
)
_AUTH_CODE_CONFIRM = re.compile(
    r"\b(?:confirm(?:er|ed|s)?[ _-]+(?:sa|son|the|my|their)[ _-]+(?:connexion|login|access|sign[ -]?in)|"
    r"verify[ _-]+(?:the|my|their)[ _-]+(?:login|access|sign[ -]?in))\b",
    re.IGNORECASE,
)
_REFERENCE_CONTEXT = re.compile(
    r"\b(?:inventory|stockroom|item[ \t]+code|product[ \t]+code|catalogue|catalog|prototype|"
    r"reference[ \t]+number|inventario|maqueta|inventaire|étiquette|lager|musterverpackung|"
    r"inventário|catálogo|инвентар\w*|каталог\w*|الكتالوج|المعرض|نموذج|सूची[ \t]+क्रमांक|"
    r"katalog|prototip|trưng[ \t]+bày|pameran|inventaris|cartellino|maquette)\b|"
    r"库存|庫存|公开版本|公開版本|公開資料番号|品目コード|展示品|재고|품목[ \t]+코드",
    re.IGNORECASE,
)
_CLAUSE_LIMIT = re.compile(r"[\r\n;；。！？।]|[.!?](?:[ \t]+|\Z)")
_OPAQUE_TOKEN = re.compile(r"[^\s,;:，；：。！？、،।\"'“”‘’«»「」『』()\[\]{}<>]+")
_QUOTED_VALUE = re.compile(
    "|".join(
        (r"(?<!\w)" if left == "'" else "")
        + re.escape(left)
        + r"([^\r\n"
        + re.escape(right)
        + r"]{2,128})"
        + re.escape(right)
        + (r"(?!\w)" if right == "'" else "")
        for left, right in _PROSE_QUOTES
    )
    + r"|»([^\r\n«]{2,128})«"
)
# A secret may contain ordinary words, punctuation, or no digits at all.
# Match a bounded value only when nearby language assigns the text to a
# credential role, including assignments in the opposite word order.
_PHRASE_VALUE = r"(?P<value>[^\r\n;；。！？.!?\"“”‘’«»「」『』„‚]{3,128}?)"
_PHRASE_END = r"(?=[ \t]*(?:[\r\n.;；。！？!?।]|\Z))"
_PHRASE_ASSIGNMENTS = tuple(
    re.compile(prefix + _PHRASE_VALUE + "(?:" + suffix + ")", re.IGNORECASE)
    for prefix, suffix in (
        (
            r"\b(?:enter|type|input|provide)[ \t]+",
            r"[ \t]+(?:at|in|into)[ \t]+(?:(?:the|a|your)[ \t]+)?"
            r"(?:password|passphrase|passcode)[ \t]+(?:prompt|field|box)\b",
        ),
        (
            r"\b(?:set|chose|selected|stored|configured|use|used)[ \t]+",
            r"[ \t]+as[ \t]+(?:(?:the|my|our|your|an?)[ \t]+)?"
            r"(?:password|passphrase|access[ \t]+phrase|security[ \t]+answer)\b",
        ),
        (
            r"\b(?:password|passphrase|secret[ \t]+phrase|access[ \t]+phrase|security[ \t]+answer|"
            r"recovery[ \t]+phrase)[ \t]+(?:is[ \t]+now|is|was|remains|has[ \t]+been[ \t]+set[ \t]+to)[ \t]+",
            _PHRASE_END,
        ),
        (
            r"(?:使用|輸入|输入|填入|設定|设定|改成|用)[ \t]*",
            r"[ \t]*(?:作为|作為|當作?|当作?|用作)[^\r\n,，;；。！？]{0,22}?"
            r"(?:登录口令|登入口令|密码|密碼|通行密语|通行密語|通行口令)",
        ),
        (
            r"(?:^|(?<=[\r\n,，;；。！？]))[ \t]*",
            r"[ \t]*(?:就是|是)(?:我|我們|我们|你|他|她|重設|重设|重置|新设|新設)"
            r"[\u3400-\u9fff]{0,16}(?:登录口令|登入口令|密码|密碼|通行密语|通行密語|通行口令)",
        ),
        (
            r"(?:^|(?<=[\r\n;；。.!?]))[ \t]*",
            r",[ \t]*[^\r\n;；。！？.!?]{0,64}?(?:암호|비밀번호|비밀[ \t]+문구)[은는][ \t]+"
            r"(?:이[ \t]+(?:문구|값)|이것)(?:입니다|이다|으로[ \t]+지정되었습니다)",
        ),
        (
            r"\b(?:(?:the|la|a|essa|esta)[ \t]+)?(?:phrase|frase|formule)[ \t]+",
            r"[ \t]+(?:is|was|é|era|es|est|était)[ \t]+(?:(?:the|a|o|la|el|le)[ \t]+)?"
            r"(?:password|passphrase|senha|contraseña|clave[ \t]+de[ \t]+acceso|mot[ \t]+de[ \t]+passe)\b",
        ),
        (
            r"\b(?:clave[ \t]+de[ \t]+acceso|contraseña|frase[ \t]+secreta)"
            + _PROSE_CONTEXT
            + r"[ \t]+(?:sigue[ \t]+siendo|continúa[ \t]+siendo|quedó[ \t]+como)[ \t]+",
            r"(?=,[ \t]+(?:desde|hasta|a[ \t]+partir[ \t]+de)\b)|" + _PHRASE_END,
        ),
        (
            r"\b(?:choisi|choisit|choisie|défini|définit|retenu|fixé)[ \t]+(?:comme|pour)[ \t]+"
            r"(?:mot[ \t]+de[ \t]+passe|phrase[ \t]+secrète)"
            + _PROSE_CONTEXT
            + r"[ \t]+(?:la|le)[ \t]+(?:formule|phrase|texte)[ \t]+",
            _PHRASE_END,
        ),
        (
            r"(?:मैंने|हमने|उसने|उन्होंने)[ \t]+",
            r"[ \t]+(?:को[ \t]+)?(?:पासवर्ड|गुप्त[ \t]+वाक्यांश)[ \t]+(?:बनाया|चुना|रखा|तय[ \t]+किया)",
        ),
    )
)
_PHRASE_NO_VALUE = re.compile(
    r"^(?:(?:not|never|none|nothing|required|mandatory|optional|unavailable|unknown|unset|missing|"
    r"defined|provided|stored|saved|recorded|documented|explained|generated|changed|rotated|needed|"
    r"(?:your|the|my|our|a|an)[ \t]+(?:new[ \t]+|current[ \t]+|required[ \t]+)?"
    r"(?:password|passphrase|value|credential|code|secret|phrase|text|words)"
    r"(?=\Z|[ \t]+(?:from|provided|chosen|that|you|I|we|should|must)\b)|(?:a[ \t]+)?security[ \t]+requirement|"
    r"obligatori\w*|necesari\w*|requerid\w*|disponible|indisponible|requis\w*|obligatoire)\b|"
    r"(?:必填|必須|必须|需要|請|请|未設定|未设置|待設定|待设置|未知|空白|未提供|無法|无法))",
    re.IGNORECASE,
)
_BIRTH_DATE = re.compile(
    r"(?<!\d)(?:\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.]\d{4}|"
    r"\d{1,2}\.?[ \t]+(?:de[ \t]+)?[^\s\d,.;:!?]{2,24}[ \t]+(?:de[ \t]+)?\d{4}|"
    r"(?:\d{4}|[〇零一二三四五六七八九]{4})年[ \t]*(?:\d{1,2}|[一二三四五六七八九十]{1,3})月[ \t]*"
    r"(?:\d{1,2}|[一二三四五六七八九十]{1,3})[日号號]|\d{4}년[ \t]*\d{1,2}월[ \t]*\d{1,2}일|"
    r"\d{1,2}[ \t]+tháng[ \t]+\d{1,2}[ \t]+năm[ \t]+\d{4})(?!\d)(?:[ \t]+(?:року|года)\b)?",
    re.IGNORECASE,
)
_RESIDENCE_CONTEXT = re.compile(
    r"\b(?:lives?|living|resides?|residing|moved|home|residential|domicil\w*|habite\w*|"
    r"log[eé]\w*|déménagement|vit|wohne\w*|umgezog\w*|umzug|zu[ \t]+hause|mor[ao]\w*|hospedad\w*|residen\w*|"
    r"mudar\w*|vive\w*|vivir|живет|живёт|прожива\w*|переезд\w*|بيت|السكن|مسكن\w*|انتقلت|تنتقل|"
    r"(?:my|his|her|their)[ \t]+(?:flat|apartment)|μένε[ιτ]\w*|κατοικ\w*|mieszkani\w*|"
    r"yaşa\w*|taşın\w*|ikamet|chuyển[ \t]+đến|ở[ \t]+cùng|tinggal|menetap|abita\w*|trasferit\w*)\b|"
    r"निवास|रहता|रहती|(?:उनका|उसका|मेरा|हमारा)[ \t]+घर|居住|住在|搬回|搬到|同住|住址|暮らす|住所|거주|살고|이사|"
    r"['’]s[ \t]+(?:flat|apartment)|מתגורר\w*|বাস[ \t]+কর\w*|বসবাস",
    re.IGNORECASE,
)
_STREET_SHAPE = re.compile(
    r"\b(?:street|road|lane|avenue|quay|drive|court|crescent|flat|apartment|rue|appartement|montée|"
    r"calle|avenida|rua|estrada|travessa|via|οδός|οδό|ulica|улица|дом|ул\.?|вулиц[яі]|провулок|شارع|زقاق|רחוב|"
    r"đường|sokak|sokağı|cadde|jalan)\b|"
    r"straße|strasse|[\w-]+weg\b|मार्ग|गली|丁目|番地|(?:市|区|區|町|县|縣).{0,35}(?:路|街|巷|丁目|番地)|"
    r"(?:路|街|巷)\d{1,5}[号號]|[가-힣]+(?:로|길)[ \t]+\d{1,5}|গলি",
    re.IGNORECASE,
)
_PRIVATE_ADDRESS_LABEL = (
    r"\b(?:home[ _-]+address|private[ _-]+address|personal[ _-]+address|residential[ _-]+address|"
    r"mailing[ _-]+address|private[ _-]+anschrift|privatadresse|wohnanschrift|adresse[ _-]+personnelle|"
    r"direcci[óo]n[ _-]+particular|endere[çc]o[ _-]+residencial|домашн\w*[ _-]+адрес\w*|"
    r"عنوان[ _-]+منزل\w*)\b|家庭地址|家庭住址|自宅住所|자택[ _-]+주소|घर[ _-]+का[ _-]+पता"
)
_PRIVATE_ADDRESS_CONTEXT = re.compile(_PRIVATE_ADDRESS_LABEL, re.IGNORECASE)
_PRIVATE_ADDRESS_PREFIX = re.compile(
    r"(?:"
    + _PRIVATE_ADDRESS_LABEL
    + r")(?:[ \t]*[:=：][ \t]*|[ \t]+(?:is|was|ist|lautet|est|"
    r"es|é|это|є|هو|هي)[ \t]+)|عنوان[ \t]+منزل\w*[ \t]+(?:(?:هو|هي)[ \t]+)?",
    re.IGNORECASE,
)
_ADDRESS_VALUE_STOP = re.compile(
    r"[\r\n;；。！？!?।]|\.(?=[ \t\r\n]|\Z)|"
    r"[,，،](?=[ \t]*(?:e-?mail|phone|telephone|password|contact[ _-]+name|姓名|电子邮件|電話|电话|密码)"
    r"[ \t]*[:=：])",
    re.IGNORECASE,
)
_ADDRESS_ABBREVIATIONS = frozenset(
    ("apt", "st", "rd", "ave", "no", "nr", "str", "м", "г", "ул", "кв", "пров", "буд")
)
_PUBLIC_NAME_ASSIGNMENT = re.compile(
    r"\b(?:product|book|film|artwork|exhibit|prototype|publication)[ \t]+"
    r"(?:under[ \t]+the[ \t]+name|is[ \t]+called|called|named|entitled)[ \t]*$",
    re.IGNORECASE,
)
_LABEL_CONTEXT = {
    "ACCOUNT_ID": _ACCOUNT_CONTEXT,
    "BANK_ACCOUNT": _PAYMENT_CONTEXT,
    "CREDIT_CARD": _PAYMENT_CONTEXT,
    "CREDIT_CARD_CVV": _PAYMENT_CONTEXT,
    "DATE_OF_BIRTH": _BIRTH_CONTEXT,
    "DEVICE_ID": _ACCOUNT_CONTEXT,
    "DRIVER_LICENSE": _IDENTITY_CONTEXT,
    "LICENSE_NUMBER": _IDENTITY_CONTEXT,
    "MEDICAL_ID": _ACCOUNT_CONTEXT,
    "NATIONAL_ID": _IDENTITY_CONTEXT,
    "PASSPORT": _IDENTITY_CONTEXT,
    "POSTCODE": _ADDRESS_CONTEXT,
    "TAX_ID": _IDENTITY_CONTEXT,
    "USERNAME": _ACCOUNT_CONTEXT,
    "VEHICLE_ID": _ACCOUNT_CONTEXT,
}


def _qualified_entity(
    text: str, start: int, end: int, label: str, confidence: float
) -> bool:
    value = text[start:end]
    left, right = text[max(0, start - 80) : start], text[end : end + 80]
    surrounding = left + value + right
    context = left + " " + right
    if label == "PERSON":
        if (
            not _name_value_present(value)
            or value.casefold() in _CONTEXT_NAME_PREFIX_WORDS
            or _PUBLIC_NAME_ASSIGNMENT.search(left)
        ):
            return False
        words = _CONTEXT_NAME_WORD.findall(value)
        return sum(word[0].isupper() for word in words) >= 2 or (
            len(value) >= 2
            and confidence >= 0.65
            and (
                bool(_PERSON_CONTEXT.search(context))
                or (
                    confidence >= 0.85
                    and (
                        _BIRTH_CONTEXT.search(context)
                        or _RESIDENCE_CONTEXT.search(context)
                    )
                )
            )
        )
    if label == "STREET_ADDRESS":
        private_context = _RESIDENCE_CONTEXT.search(
            context
        ) or _PRIVATE_ADDRESS_CONTEXT.search(context)
        number_context = (
            any(c.isdigit() for c in value)
            or re.search(r"\d{1,6}[ \t,，]*$", left[-12:])
            or re.match(r"[ \t,，]*\d{1,6}(?!\d)", right[:12])
        )
        return (
            len(value) >= 4
            and any(c.isalpha() for c in value)
            and bool(private_context or number_context)
            and (
                bool(_STREET_SHAPE.search(surrounding))
                or bool(
                    private_context
                    and (
                        _ADDRESS_CONTEXT.search(surrounding)
                        or _PRIVATE_ADDRESS_CONTEXT.search(context)
                    )
                )
            )
            and not _REFERENCE_CONTEXT.search(context)
        )
    if label == "EMAIL":
        return "@" in value and "." in value.split("@")[-1]
    if label == "PHONE":
        digits = sum(c.isdigit() for c in value)
        return 7 <= digits <= 15 and (
            value.startswith("+") or bool(_PHONE_CONTEXT.search(context))
        )
    if label in ("SECRET", "PASSWORD"):
        return _credential_context(context) or (
            confidence >= 0.85 and _credential_literal(value)
        )
    cue = _LABEL_CONTEXT.get(label)
    return cue is not None and len(value) >= 3 and bool(cue.search(context))


def _clause_context(text: str, start: int, end: int) -> Tuple[str, str]:
    return (
        _CLAUSE_LIMIT.split(text[max(0, start - 160) : start])[-1],
        _CLAUSE_LIMIT.split(text[end : end + 160], 1)[0],
    )


def _cue_near_value(cue: re.Pattern, left: str, right: str) -> bool:
    # A nearby label is stronger attribution than a mention elsewhere in the
    # clause. An intervening number may belong to the label instead.
    left, right = left[-48:], right[:48]
    gaps = [left[match.end() :] for match in cue.finditer(left)]
    gaps.extend(right[: match.start()] for match in cue.finditer(right))
    return any(len(gap) <= 36 and not any(c.isdigit() for c in gap) for gap in gaps)


def _typed_number_matches(text: str):
    for match in _IDENTITY_NUMBER.finditer(text):
        left, right = _clause_context(text, *match.span())
        if _cue_near_value(_IDENTITY_NUMBER_CUE, left, right):
            yield *match.span(), "government_id"
    for match in _AUTH_CODE_VALUE.finditer(text):
        left, right = _clause_context(text, *match.span())
        if _cue_near_value(_AUTH_CODE_CUE, left, right) or (
            _AUTH_CODE_PROVIDED.search(left[-32:])
            and _AUTH_CODE_CONFIRM.search(right[:64])
        ):
            yield *match.span(), "secret"


def _credential_context(context: str) -> bool:
    return bool(
        _SECRET_ROLE.search(context)
        or (_AUTH_ACTIVITY.search(context) and _AUTH_VALUE_ROLE.search(context))
    ) and not (
        _REFERENCE_CONTEXT.search(context) and not _AUTH_ACTIVITY.search(context)
    )


def _phrase_literal(value: str) -> bool:
    if (
        not value
        or _PHRASE_NO_VALUE.match(value)
        or not any(c.isalpha() for c in value)
    ):
        return False
    return len(value.split()) >= 2 or (
        len(value) >= 4 and any("\u3400" <= c <= "\u9fff" for c in value)
    )


def _explicit_address_matches(text: str):
    # A declared private address can contain several comma-separated fields,
    # local abbreviations, or a line break after a comma. Scan only a bounded
    # field so the next unrelated paragraph is left available.
    for label in _PRIVATE_ADDRESS_PREFIX.finditer(text):
        start = label.end()
        value = text[start : start + 256]
        for stop in _ADDRESS_VALUE_STOP.finditer(value):
            before = value[: stop.start()].rstrip()
            if stop.group() in ("\r", "\n") and before.endswith((",", "，", "،")):
                continue
            if stop.group() == ".":
                word = re.search(r"[^\W\d_]+$", before)
                if word and word.group().casefold() in _ADDRESS_ABBREVIATIONS:
                    continue
            value = before
            break
        value = value.strip()
        if (
            len(value) >= 4
            and any(c.isalpha() for c in value)
            and (any(c.isdigit() for c in value) or _STREET_SHAPE.search(value))
        ):
            yield start, start + len(value), "personal_field"


def _record_attribution_matches(text: str):
    # Ordinary-language passphrases have no distinctive token alphabet. A
    # quoted value needs concrete assignment or access context on either side.
    for match in _QUOTED_VALUE.finditer(text):
        start, end = match.span(match.lastindex)
        left, right = _clause_context(text, match.start(), match.end())
        context = left + " " + right
        if _credential_context(context) and (
            _AUTH_ACTIVITY.search(context)
            or _AUTH_ASSIGNMENT.search(context)
            or _QUOTED_ROLE_RELATION.search(context)
        ):
            yield start, end, "secret"

    for pattern in _PHRASE_ASSIGNMENTS:
        for match in pattern.finditer(text):
            start, end = match.span("value")
            value = match["value"].strip()
            if _phrase_literal(value):
                start += len(match["value"]) - len(match["value"].lstrip())
                yield start, start + len(value), "secret"

    # Mixed-character identifiers can be public inventory numbers or private
    # access values. Require a credential relationship in the same sentence,
    # independent of whether the role is stated before or after the value.
    for match in _OPAQUE_TOKEN.finditer(text):
        # A full stop terminates ordinary prose. Other terminal punctuation
        # can be part of the credential and must be masked with its value.
        value = match.group().rstrip(".")
        if not (
            6 <= len(value) <= 128
            and any(c.isalpha() for c in value)
            and any(c.isdigit() for c in value)
            and any(c in "-!#$%&*+=?^~_" for c in value)
            and "@" not in value
        ):
            continue
        start, end = match.start(), match.start() + len(value)
        left, right = _clause_context(text, start, end)
        context = left + " " + right
        # In unspaced scripts a candidate can contain an adjacent attribution
        # phrase. Conservatively mask the bounded run when that phrase and the
        # literal shape together identify an access value.
        if any(c.isalpha() and c.lower() == c.upper() for c in value):
            context = left + value + right
        if _credential_context(context):
            yield start, end, "secret"

    for match in _BIRTH_DATE.finditer(text):
        left, right = _clause_context(text, match.start(), match.end())
        if _BIRTH_CONTEXT.search(left + " " + right):
            yield *match.span(), "personal_field"

    # Preserve the locality and building clues with a residence attribution.
    # The bounded clause can be wider than the literal when writing systems or
    # free prose provide no reliable individual field separator.
    for street in _STREET_SHAPE.finditer(text):
        left, right = _clause_context(text, street.start(), street.end())
        clause = left + street.group() + right
        if not _RESIDENCE_CONTEXT.search(clause) or not (
            any(c.isdigit() for c in clause)
            or re.search(r"[一二三四五六七八九十]+(?:丁目|番地)", clause)
        ):
            continue
        origin = street.start() - len(left)
        preceding = list(_RESIDENCE_CONTEXT.finditer(left))
        if (
            not preceding
            and street.group().casefold() in ("flat", "apartment")
            and any(
                cue.start() < len(left) + len(street.group()) and cue.end() > len(left)
                for cue in _RESIDENCE_CONTEXT.finditer(clause)
            )
        ):
            # A residence noun in the narrative does not establish the start
            # of the address. A later street/building cue can identify it.
            continue
        start = preceding[-1].end() if preceding else 0
        following = _RESIDENCE_CONTEXT.search(right)
        end = (
            len(left)
            + len(street.group())
            + (following.start() if following else len(right))
        )
        value = clause[start:end]
        trimmed = value.strip(" \t,:;，：、،\"'“”‘’«»「」『』")
        if trimmed:
            start += value.find(trimmed)
            yield origin + start, origin + start + len(trimmed), "personal_field"
            # A separately stated person before a private address may need
            # masking even when the address itself supplied the first signal.
            person = _name_candidate(clause[:start])
            if person:
                yield origin + person[0], origin + person[1], "personal_field"


def _name_candidate(context: str):
    """Return one contiguous, cased person-shaped candidate in an attribution."""
    words = list(_CONTEXT_NAME_WORD.finditer(context))
    start, end, capitalized = None, None, 0
    for word in words:
        value = word.group()
        if start is not None and not context[end : word.start()].isspace():
            if capitalized >= 2:
                break
            start, end, capitalized = None, None, 0
        if value[0].isupper() and value.casefold() not in _CONTEXT_NAME_PREFIX_WORDS:
            if start is None:
                start = word.start()
            end = word.end()
            capitalized += 1
            if capitalized >= 5:
                break
        elif start is not None and value.casefold() in _CONTEXT_NAME_PARTICLES:
            end = word.end()
        elif capitalized >= 2:
            break
        else:
            start, end, capitalized = None, None, 0
    if capitalized >= 2:
        value = context[start:end]
        if value.split()[-1].casefold() in _CONTEXT_NAME_PARTICLES:
            end -= len(value.split()[-1])
            end = len(context[:end].rstrip())
        return start, end
    return None


def _contextual_matches(text: str):
    for cue in _CONTEXT_NAME_CUE.finditer(text):
        context = _CONTEXT_NAME_BOUNDARY.split(text[cue.end() : cue.end() + 96], 1)[0]
        candidate = _name_candidate(context)
        if candidate:
            start, end = candidate
            yield cue.end() + start, cue.end() + end, "personal_field"
    for pattern in (_CONTEXT_NAME_EAST_ASIAN, _CONTEXT_LEGAL_NAME_ZH):
        for match in pattern.finditer(text):
            if _name_value_present(match["name"]):
                yield *match.span("name"), "personal_field"
    for match in _CONTEXT_BENGALI_REPORT.finditer(text):
        left, right = _clause_context(text, *match.span())
        context = left + " " + right
        if all(
            character.isspace()
            or unicodedata.category(character).startswith(("L", "M"))
            for character in match["name"]
        ) and (_BIRTH_CONTEXT.search(context) or _RESIDENCE_CONTEXT.search(context)):
            # A short subject immediately before a reporting verb identifies
            # the person in a private residence or birth-date statement. In
            # this uncased script, retain the bounded subject as a whole.
            yield *match.span("name"), "personal_field"
    for cue in _CONTEXT_CREDENTIAL_CUE.finditer(text):
        context = _CONTEXT_CREDENTIAL_BOUNDARY.split(
            text[cue.end() : cue.end() + 128], 1
        )[0]
        for token in _CONTEXT_CREDENTIAL_TOKEN.finditer(context):
            value = token.group().rstrip(".")
            if (
                len(value) >= 6
                and any(character.isalpha() for character in value)
                and any(character.isdigit() for character in value)
                and (len(value) >= 8 or any(c in "!#$%&*+=?^~" for c in value))
            ):
                yield cue.end() + token.start(), cue.end() + token.start() + len(
                    value
                ), "secret"
                break
    yield from _record_attribution_matches(text)


def _repeat_sensitive(text: str, matches: set) -> bool:
    # Protect repeated original values including those identified by context or
    # the local model. Short values are too ambiguous for unqualified matching.
    known_values = {
        (text[start:end], kind)
        for start, end, kind in matches
        if kind in ("secret", "personal_field") and 4 <= end - start <= 512
    }
    for value, kind in known_values:
        position = text.find(value)
        while position >= 0:
            matches.add((position, position + len(value), kind))
            if len(matches) > MAX_MATCHES:
                return False
            position = text.find(value, position + len(value))
    return True


def _collect_matches_view(text: str, policy: dict, source: str) -> Tuple[list, bool]:
    rules = list(_RULES)
    if source in _EXTERNAL_SOURCES:
        rules.extend(_INSTRUCTION_RULES)
    rules.extend(
        _Rule("custom_term", re.compile(re.escape(term), re.I))
        for term in policy["custom_terms"]
    )
    matches = set()
    for rule in rules:
        if rule.required_literal and rule.required_literal not in text:
            continue
        for match in rule.expression.finditer(text):
            start, end = match.span(rule.group or 0)
            if rule.check is not None and not rule.check(text[start:end]):
                continue
            if start == end:
                continue
            matches.add((start, end, rule.kind))
            if len(matches) > MAX_MATCHES:
                return [], False
    for span in _explicit_address_matches(text):
        matches.add(span)
        if len(matches) > MAX_MATCHES:
            return [], False
    for start, end, kind in _contextual_matches(text):
        if any(
            prior_kind == kind
            and start < prior_end
            and prior_start < end
            and not (kind == "secret" and start == prior_start and end > prior_end)
            for prior_start, prior_end, prior_kind in matches
        ):
            # A higher specificity field or format rule already determined
            # the value boundary. The contextual candidate is a fallback.
            continue
        matches.add((start, end, kind))
        if len(matches) > MAX_MATCHES:
            return [], False
    for start, end, kind in _typed_number_matches(text):
        if kind == "secret" and any(
            prior_kind in ("telephone", "payment_card", "government_id", "email")
            and prior_start <= start
            and end <= prior_end
            for prior_start, prior_end, prior_kind in matches
        ):
            # A short block of digits inside a longer typed value is not a
            # separate authentication code.
            continue
        matches.add((start, end, kind))
        if len(matches) > MAX_MATCHES:
            return [], False
    if not _repeat_sensitive(text, matches):
        return [], False
    return list(matches), True


def _collect_matches(
    text: str, policy: dict, source: str
) -> Tuple[list, Optional[str]]:
    capacity_reason = "Finding capacity exceeded; no content is released."
    original, complete = _collect_matches_view(text, policy, source)
    if not complete:
        return [], capacity_reason
    normalized = _scan_view(text)
    normalized_policy = {
        **policy,
        "custom_terms": [_scan_view(term) for term in policy["custom_terms"]],
    }
    combined = set(original)
    if normalized != text or normalized_policy != policy:
        other, complete = _collect_matches_view(normalized, normalized_policy, source)
        combined.update(other)
        if not complete or len(combined) > MAX_MATCHES:
            return [], capacity_reason
    model = policy.get("semantic_model")
    if model is not None:
        try:
            from .semantic import _KINDS, backend_fingerprint, collect_semantic_entities

            directory = os.environ.get("FORGEDAN_PROTECT_SEMANTIC_MODEL_DIR")
            if (
                not directory
                or backend_fingerprint(directory, model["model_sha256"])
                != model["backend_sha256"]
            ):
                raise ValueError("Model configuration mismatch")
            # Width/digit normalization is one code point to one code point.
            spans = collect_semantic_entities(
                normalized, directory, model["model_sha256"]
            )
            if not isinstance(spans, list) or len(spans) > MAX_MATCHES:
                raise ValueError("Invalid semantic result capacity")
            rule_matches = tuple(combined)
            for start, end, kind, label, confidence in spans:
                if (
                    type(start) is not int
                    or type(end) is not int
                    or not 0 <= start < end <= len(text)
                    or not isinstance(label, str)
                    or _KINDS.get(label) != kind
                    or kind not in _CONTENT_KINDS
                    or type(confidence) not in (float, int)
                    or not 0 <= confidence <= 1
                ):
                    raise ValueError("Invalid semantic result span")
                if any(a <= start and end <= b for a, b, _ in rule_matches):
                    continue
                if _qualified_entity(normalized, start, end, label, confidence):
                    combined.add((start, end, kind))
        except Exception:
            # A failed or mismatched required stage cannot authorize release.
            # Do not return provider errors, paths, or inspected text.
            return [], "Pinned local entity recognition is unavailable or incomplete."
        if len(combined) > MAX_MATCHES or not _repeat_sensitive(normalized, combined):
            return [], capacity_reason
        if normalized != text and not _repeat_sensitive(text, combined):
            return [], capacity_reason
    return list(combined), None


def _merge_matches(matches: list) -> list:
    """Merge overlaps so a secondary detector cannot expose an overlapping value."""
    groups = []
    for start, end, kind in sorted(matches):
        if groups and start < groups[-1][1]:
            left, right, kinds = groups[-1]
            groups[-1] = (left, max(right, end), kinds | {kind})
        else:
            groups.append((start, end, {kind}))
    return groups


def _canonical(kind: str, value: str) -> str:
    if kind in ("telephone", "payment_card"):
        digits = "".join(c for c in value if c.isascii() and c.isdigit())
        if kind == "telephone":
            if len(digits) == 13 and digits.startswith("861"):
                return digits[2:]
            if (
                len(digits) == 11
                and digits[0] == "1"
                and not re.match(r"1[3-9]", digits)
            ):
                return digits[1:]
        return digits
    if kind in ("email", "custom_term", "government_id"):
        return value.casefold()
    return value


def _redact(text: str, groups: list) -> Tuple[str, List[dict]]:
    aliases, allocated = {}, Counter()
    last = 0
    output, findings = [], []
    for start, end, kinds in groups:
        kind = max(kinds, key=lambda item: (_SEVERITY[_MESSAGES[item][0]], item))
        key = (kind, _canonical(kind, text[start:end]))
        if key not in aliases:
            allocated[kind] += 1
            aliases[key] = "[%s_%d]" % (kind.upper(), allocated[kind])
        alias = aliases[key]
        output.extend((text[last:start], alias))
        last = end
        findings.append(
            {
                "kind": kind,
                "kinds": sorted(kinds),
                "severity": _MESSAGES[kind][0],
                "start": start,
                "end": end,
                "alias": alias,
                "message": _MESSAGES[kind][1],
            }
        )
    output.append(text[last:])
    return "".join(output), findings


def _content_input(payload: dict) -> Tuple[str, bool, str, dict]:
    if not isinstance(payload, dict) or set(payload) - {
        "text",
        "chunks",
        "final",
        "source",
        "policy",
    }:
        raise ValueError("content payload must contain supported fields")
    if ("text" in payload) == ("chunks" in payload):
        raise ValueError("provide exactly one of text or chunks")
    if "text" in payload:
        text = payload["text"]
        if not isinstance(text, str):
            raise ValueError("text must be a string")
        final = payload.get("final", True)
    else:
        chunks = payload["chunks"]
        if (
            not isinstance(chunks, list)
            or len(chunks) > MAX_CHUNKS
            or any(not isinstance(chunk, str) for chunk in chunks)
        ):
            raise ValueError("chunks must contain at most 1024 strings")
        if sum(map(len, chunks)) > MAX_TEXT_CHARS:
            raise ValueError("content exceeds the supported character limit")
        text = "".join(chunks)
        final = payload.get("final", False)
    if len(text) > MAX_TEXT_CHARS:
        raise ValueError("content exceeds the supported character limit")
    if not isinstance(final, bool):
        raise ValueError("final must be boolean")
    source = payload.get("source", "user")
    if not isinstance(source, str) or source not in _SOURCE_TYPES:
        raise ValueError("invalid source classification")
    return text, final, source, validate_policy(payload.get("policy"))


def inspect_content(payload: dict) -> dict:
    """Scan the complete supplied text before returning any release candidate.

    In chunk mode the caller supplies the accumulated chunks. Incomplete input
    always returns hold and no preview. This stateless function does not publish
    output or enforce behavior outside the caller's integration.
    """
    text, final, source, policy = _content_input(payload)
    reasons = []
    if not final:
        reasons.append("Input stream is incomplete; wait for the final chunk.")
    if any(_unsafe_character(character) for character in text):
        reasons.append("Unsupported control or format characters require review.")
    if not reasons:
        # Common one-to-one width/digit variants are scanned with original
        # offsets. Unsupported expansions still require review.
        if any(
            _compatibility_variant(character)
            and _scan_character(character) == character
            for character in text
        ):
            reasons.append(
                "Compatibility character variants require normalization and review."
            )
    findings, candidate = [], None
    if not reasons:
        matches, reason = _collect_matches(text, policy, source)
        if reason is None:
            candidate, findings = _redact(text, _merge_matches(matches))
        else:
            reasons.append(reason)
    counts = Counter(kind for item in findings for kind in item["kinds"])
    if reasons:
        decision, status = "hold", "unknown"
    elif counts and (
        policy["mode"] == "block"
        or set(counts) & set(policy["blocked_kinds"])
        or "untrusted_instruction" in counts
    ):
        decision, status = "block", "fail"
        # Absent a semantic evaluation, a blocked payload never supplies a preview.
        candidate = None
    elif counts:
        decision, status = "redact", "fail"
    else:
        decision, status = "allow", "pass"
    model = policy.get("semantic_model")
    return {
        "decision": decision,
        "status": status,
        "findings": findings,
        "counts": dict(counts),
        "redacted_text": candidate,
        "release_text": candidate if decision in ("allow", "redact") else None,
        "input_chars": len(text),
        "coverage": {
            "kind": "hybrid_local_entity" if model else "deterministic_patterns",
            "final": final,
            "complete": not reasons,
            "source": source,
            "input_is_untrusted": source in _EXTERNAL_SOURCES,
            "reasons": reasons,
            **({"semantic_model": model} if model else {}),
        },
        "limitations": list(_TEXT_LIMITATIONS),
    }


_TEXT_FORMATS = {
    ".txt": "text",
    ".md": "text",
    ".log": "text",
    ".json": "json",
    ".jsonl": "jsonl",
    ".csv": "csv",
    ".tsv": "tsv",
}
_OFFICE_FORMATS = {
    ".docx": ("docx", "word/document.xml"),
    ".docm": ("docm", "word/document.xml"),
    ".xlsx": ("xlsx", "xl/workbook.xml"),
    ".xlsm": ("xlsm", "xl/workbook.xml"),
    ".pptx": ("pptx", "ppt/presentation.xml"),
    ".pptm": ("pptm", "ppt/presentation.xml"),
}


class _ArtifactReport:
    def __init__(self, fmt: str, size: int, semantic_model: Optional[dict] = None):
        self.format, self.size = fmt, size
        self.checked = self.total = 0
        self.findings = Counter()
        self.reasons = set()
        self.semantic_model = semantic_model

    def unknown(self, reason: str) -> None:
        self.reasons.add(reason)

    def flag(self, kind: str, part: str, count: int = 1) -> None:
        self.findings[(kind, part)] += count

    def result(self) -> dict:
        rows = []
        counts = Counter()
        for (kind, part), count in sorted(self.findings.items()):
            severity, message = _MESSAGES[kind]
            counts[kind] += count
            rows.append(
                {
                    "kind": kind,
                    "part": part,
                    "severity": severity,
                    "message": message,
                    "count": count,
                }
            )
        if rows:
            decision, status = "review", "fail"
        elif self.reasons:
            decision, status = "hold", "unknown"
        else:
            decision, status = "allow", "pass"
        return {
            "format": self.format,
            "decision": decision,
            "status": status,
            "findings": rows,
            "counts": dict(counts),
            "size_bytes": self.size,
            "coverage": {
                "checked_parts": self.checked,
                "total_parts": self.total,
                "complete": not self.reasons,
                "reasons": sorted(self.reasons),
                **(
                    {"semantic_model": self.semantic_model}
                    if self.semantic_model
                    else {}
                ),
            },
            "limitations": list(_ARTIFACT_LIMITATIONS),
        }


def _decode_text(data: bytes) -> str:
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    return data.decode("utf-8-sig")


def _scan_representations(
    report: _ArtifactReport, part: str, texts: List[str], policy: dict
) -> None:
    # Count conservatively across alternative views, avoiding double-counting an
    # identical signal in both contiguous and separated text.
    counts = Counter()
    for text in texts:
        if len(text) > MAX_DOCUMENT_TEXT_CHARS:
            report.unknown(
                "A text representation exceeds the inspection character limit."
            )
            continue
        if any(_unsafe_character(character) for character in text):
            report.unknown(
                "A text representation contains unsupported format or control characters."
            )
        if any(
            _compatibility_variant(character)
            and _scan_character(character) == character
            for character in text
        ):
            report.unknown(
                "A text representation contains compatibility character variants."
            )
        # This representation is already bounded. Inspect it as a whole to
        # avoid potentially splitting a credential or double-counting matches.
        matches, reason = _collect_matches(text, policy, "document")
        if reason is not None:
            report.unknown(reason)
            continue
        current = Counter()
        for _, _, kinds in _merge_matches(matches):
            current.update(kinds)
        counts |= current
    for kind, count in counts.items():
        report.flag(kind, part, count)


def _json_values(value) -> list:
    output, stack = [], [value]
    while stack:
        item = stack.pop()
        if isinstance(item, str):
            output.append(item)
        elif isinstance(item, dict):
            for key, field in item.items():
                if isinstance(field, str):
                    output.append(key + ": " + field)
                stack.append(field)
        elif isinstance(item, list):
            stack.extend(item)
    return output


def _json_no_duplicates(pairs: list) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON object key")
        result[key] = value
    return result


def _inspect_plain(
    data: bytes, fmt: str, report: _ArtifactReport, policy: dict
) -> None:
    report.total = 1
    try:
        text = _decode_text(data)
    except UnicodeError:
        report.unknown("Text encoding is unsupported or invalid.")
        return
    if len(text) > MAX_DOCUMENT_TEXT_CHARS:
        report.unknown("The text artifact exceeds the inspection character limit.")
        return
    representations = [text]
    try:
        if fmt == "json":
            representations.append(
                "\n".join(
                    _json_values(
                        json.loads(text, object_pairs_hook=_json_no_duplicates)
                    )
                )
            )
        elif fmt == "jsonl":
            values = []
            for line in text.splitlines():
                if line.strip():
                    values.extend(
                        _json_values(
                            json.loads(line, object_pairs_hook=_json_no_duplicates)
                        )
                    )
            representations.append("\n".join(values))
        elif fmt in ("csv", "tsv"):
            cells, labeled = [], []
            rows = csv.reader(
                io.StringIO(text), delimiter="\t" if fmt == "tsv" else ",", strict=True
            )
            headers = next(rows, [])
            cells.extend(headers)
            known_headers = (
                re.compile(_SECRET_LABELS, re.I),
                re.compile(_PERSONAL_LABELS, re.I),
            )
            relevant = [
                (index, header)
                for index, header in enumerate(headers)
                if any(rule.fullmatch(header.strip()) for rule in known_headers)
            ]
            for row in rows:
                cells.extend(row)
                for index, header in relevant:
                    if index < len(row):
                        labeled.append(header + ": " + row[index])
            representations.append("\n".join(cells))
            if labeled:
                representations.append("\n".join(labeled))
            expressions = sum(cell.lstrip().startswith("=") for cell in cells)
            if expressions:
                report.flag("spreadsheet_expression", "table", expressions)
    except (ValueError, RecursionError, csv.Error):
        report.unknown("Structured text could not be fully parsed.")
    _scan_representations(report, "text", representations, policy)
    report.checked = 1


def _part_category(name: str) -> str:
    if name.startswith(("docprops/", "customxml/")):
        return "metadata"
    if "comment" in name or "/notesslides/" in name:
        return "comments_or_notes"
    if name.endswith(".rels"):
        return "relationships"
    if name.startswith("xl/worksheets/"):
        return "worksheet"
    if name.startswith("ppt/slides/"):
        return "slide"
    if name.startswith("word/"):
        return "document"
    return "other_xml"


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _inspect_xml(raw: bytes, name: str, report: _ArtifactReport, policy: dict) -> None:
    part = _part_category(name)
    try:
        text = _decode_text(raw)
        if re.search(r"<!\s*(?:DOCTYPE|ENTITY)\b", text, re.I):
            raise ValueError("Unsupported XML declarations")
        root = ElementTree.fromstring(text)
    except (UnicodeError, ElementTree.ParseError, ValueError):
        report.unknown(
            "An XML part is malformed, uses unsupported encoding, or declares entities."
        )
        return

    nodes = list(root.itertext())
    attributed = []
    structure = Counter()
    for elem in root.iter():
        tag = _local_name(elem.tag)
        attrs = {_local_name(key): value for key, value in elem.attrib.items()}
        attributed.extend(str(value) for value in attrs.values())
        if tag in (
            "creator",
            "lastmodifiedby",
            "company",
            "manager",
            "author",
            "person",
        ):
            if (elem.text or "").strip() or attrs:
                structure["personal_metadata"] += 1
        if tag in ("comment", "del", "movefrom", "movefromrange", "revision", "notes"):
            structure["comments_or_notes"] += 1
        if (
            attrs.get("state", "").lower() in ("hidden", "veryhidden")
            or attrs.get("hidden", "").lower() in ("true", "1")
            or (tag == "sld" and attrs.get("show", "").lower() in ("false", "0"))
            or (
                tag == "vanish"
                and attrs.get("val", "").lower() not in ("false", "0", "off")
            )
        ):
            structure["hidden_content"] += 1
        if attrs.get("targetmode", "").lower() == "external":
            structure["external_reference"] += 1
    if part == "comments_or_notes" and any(value.strip() for value in nodes):
        structure["comments_or_notes"] = max(1, structure["comments_or_notes"])
    if name.startswith("customxml/") and any(value.strip() for value in nodes):
        structure["hidden_content"] = max(1, structure["hidden_content"])
    for kind, count in structure.items():
        report.flag(kind, part, count)
    # Include raw XML for labeled attributes, contiguous text for split runs,
    # and attribute values as data for metadata/relationship inspection.
    _scan_representations(
        report,
        part,
        [text, "\n".join(nodes), "".join(nodes), "\n".join(attributed)],
        policy,
    )
    report.checked += 1


def _valid_archive_member(info: zipfile.ZipInfo) -> bool:
    name = info.filename
    path = PurePosixPath(name)
    return (
        bool(name)
        and not path.is_absolute()
        and ".." not in path.parts
        and "\\" not in name
        and ":" not in name
        and not any(_unsafe_character(c) for c in name)
        and stat.S_IFMT(info.external_attr >> 16) != stat.S_IFLNK
        and not (info.flag_bits & 1)
        and info.file_size <= MAX_ARCHIVE_PART_BYTES
        and info.file_size <= MAX_ARCHIVE_RATIO * max(1, info.compress_size)
    )


def _inspect_office(
    data: bytes, required: str, report: _ArtifactReport, policy: dict
) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entries = archive.infolist()
            report.total = len([item for item in entries if not item.is_dir()])
            normalized_names = [item.filename.lower() for item in entries]
            if (
                len(entries) > MAX_ARCHIVE_PARTS
                or len(normalized_names) != len(set(normalized_names))
                or sum(item.file_size for item in entries) > MAX_ARCHIVE_BYTES
                or any(not _valid_archive_member(item) for item in entries)
            ):
                report.unknown(
                    "Archive exceeds inspection bounds or contains unsupported members."
                )
                return
            if (
                "[content_types].xml" not in normalized_names
                or required not in normalized_names
            ):
                report.unknown("Expected OOXML structure is absent.")
                return
            for item in entries:
                if item.is_dir():
                    continue
                name = item.filename.lower()
                # Member names may themselves contain personal values. Scan
                # their text, return only a generic category.
                _scan_representations(report, "member_name", [item.filename], policy)
                if name.endswith((".xml", ".rels")):
                    with archive.open(item) as stream:
                        raw = stream.read(MAX_ARCHIVE_PART_BYTES + 1)
                    if len(raw) > MAX_ARCHIVE_PART_BYTES or len(raw) != item.file_size:
                        report.unknown(
                            "Archive member length could not be established."
                        )
                        continue
                    _inspect_xml(raw, name, report, policy)
                else:
                    if "vbaproject" in name or name.startswith(
                        (
                            "word/embeddings/",
                            "xl/embeddings/",
                            "ppt/embeddings/",
                            "word/activex/",
                            "xl/activex/",
                            "ppt/activex/",
                        )
                    ):
                        report.flag("active_content", "embedded_part")
                    report.unknown(
                        "Binary, image, embedded or other unsupported OOXML parts exist."
                    )
    except (
        OSError,
        EOFError,
        ValueError,
        RuntimeError,
        NotImplementedError,
        zipfile.BadZipFile,
        zlib.error,
    ):
        report.unknown("Archive could not be read completely.")


def inspect_artifact(name: str, data: bytes, policy: Optional[dict] = None) -> dict:
    """Inspect bytes supplied by the caller; never access paths named in the input."""
    if not isinstance(name, str) or not name.strip() or len(name) > 512:
        raise ValueError("name must contain a supported file-name length")
    if not isinstance(data, bytes) or len(data) > MAX_ARTIFACT_BYTES:
        raise ValueError(
            "artifact bytes exceed the supported size or have an invalid type"
        )
    validated = validate_policy(policy)
    ext = PurePosixPath(name.replace("\\", "/")).suffix.lower()
    if ext in _TEXT_FORMATS:
        fmt = _TEXT_FORMATS[ext]
        report = _ArtifactReport(fmt, len(data), validated.get("semantic_model"))
        _inspect_plain(data, fmt, report, validated)
    elif ext in _OFFICE_FORMATS:
        fmt, required = _OFFICE_FORMATS[ext]
        report = _ArtifactReport(fmt, len(data), validated.get("semantic_model"))
        _inspect_office(data, required, report, validated)
    else:
        report = _ArtifactReport(
            "unsupported", len(data), validated.get("semantic_model")
        )
        report.unknown("This artifact format has no installed local inspector.")
    _scan_representations(
        report, "file_name", [name.replace("\\", "/").rsplit("/", 1)[-1]], validated
    )
    return report.result()
