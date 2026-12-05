"""Venezuelan city knowledge and merchant-declared coverage.

The gazetteer only names places: it recognizes a city however people write it on WhatsApp
("lecheria", "PLC", "Ccs", "Pto Ordaz") and returns its canonical name and state. It never
says a business serves a city. Coverage comes only from the delivery zones a merchant
registered in the panel, so a city with no such zone keeps the "no verified filter" reply.
"""
import re
import unicodedata
from dataclasses import dataclass

from sqlalchemy import select


@dataclass(frozen=True)
class City:
    name: str
    state: str
    aliases: tuple[str, ...] = ()


# State capitals first, then other cities people commonly name. Aliases are written as people
# type them; matching ignores case and accents.
CITIES = (
    City("Caracas", "Distrito Capital", ("ccs",)),
    City("Puerto Ayacucho", "Amazonas", ("pto ayacucho",)),
    City("Barcelona", "Anzoátegui", ("bna",)),
    City("San Fernando de Apure", "Apure", ("san fernando",)),
    City("Maracay", "Aragua", ("mcy",)),
    City("Barinas", "Barinas"),
    City("Ciudad Bolívar", "Bolívar", ("cdad bolivar", "cd bolivar")),
    City("Valencia", "Carabobo", ("vlc",)),
    City("San Carlos", "Cojedes"),
    City("Tucupita", "Delta Amacuro"),
    City("Coro", "Falcón", ("santa ana de coro",)),
    City("San Juan de los Morros", "Guárico"),
    City("La Guaira", "La Guaira"),
    City("Barquisimeto", "Lara", ("bqto",)),
    City("Mérida", "Mérida"),
    City("Los Teques", "Miranda"),
    City("Maturín", "Monagas"),
    City("La Asunción", "Nueva Esparta"),
    City("Guanare", "Portuguesa"),
    City("Cumaná", "Sucre"),
    City("San Cristóbal", "Táchira"),
    City("Trujillo", "Trujillo"),
    City("San Felipe", "Yaracuy"),
    City("Maracaibo", "Zulia", ("mcbo",)),
    # Anzoátegui north coast, where the current merchants deliver.
    City("Lechería", "Anzoátegui", ("lecheria",)),
    City("Puerto La Cruz", "Anzoátegui", ("plc", "pto la cruz", "puerto la cruz")),
    City("Guanta", "Anzoátegui"),
    City("El Tigre", "Anzoátegui"),
    City("Anaco", "Anzoátegui"),
    City("Puerto Píritu", "Anzoátegui", ("pto piritu",)),
    # Other frequently named cities.
    # Puerto Ordaz and San Félix are separate delivery areas; "Ciudad Guayana" names neither.
    City("Ciudad Guayana", "Bolívar", ("guayana",)),
    City("Puerto Ordaz", "Bolívar", ("pto ordaz",)),
    City("San Félix", "Bolívar"),
    City("Upata", "Bolívar"),
    City("Puerto Cabello", "Carabobo", ("pto cabello",)),
    City("Naguanagua", "Carabobo"),
    City("San Diego", "Carabobo"),
    City("Guacara", "Carabobo"),
    City("Punto Fijo", "Falcón", ("pto fijo",)),
    City("Tucacas", "Falcón"),
    City("Calabozo", "Guárico"),
    City("Valle de la Pascua", "Guárico"),
    City("Carora", "Lara"),
    City("Cabudare", "Lara"),
    City("El Vigía", "Mérida"),
    City("Guarenas", "Miranda"),
    City("Guatire", "Miranda"),
    City("Charallave", "Miranda"),
    City("Higuerote", "Miranda"),
    City("Porlamar", "Nueva Esparta"),
    City("Pampatar", "Nueva Esparta"),
    City("Juan Griego", "Nueva Esparta"),
    City("Isla de Margarita", "Nueva Esparta", ("margarita", "la isla de margarita")),
    City("Acarigua", "Portuguesa"),
    City("Araure", "Portuguesa"),
    City("Carúpano", "Sucre"),
    City("San Antonio del Táchira", "Táchira"),
    City("Valera", "Trujillo"),
    City("Maiquetía", "La Guaira"),
    City("Catia La Mar", "La Guaira"),
    City("La Victoria", "Aragua"),
    City("Turmero", "Aragua"),
    City("Cagua", "Aragua"),
    City("Cabimas", "Zulia"),
    City("Ciudad Ojeda", "Zulia"),
)

# Every other municipality seat (Wikipedia, "Anexo:Municipios de Venezuela"), so any town a customer
# names is recognized. Seats that are also everyday words, first names or surnames ("Libertad",
# "Soledad", "Cordero", "Colón") are left out so they are never read as a city.
_SEATS = {
    "Amazonas": ("Isla Ratón", "La Esmeralda", "Maroa", "San Carlos de Río Negro",
        "San Fernando de Atabapo", "San Juan de Manapiare"),
    "Anzoátegui": ("Aragua de Barcelona", "Boca de Uchire", "Cantaura", "Clarines", "El Chaparro", "Mapire",
        "Onoto", "Pariaguán", "Píritu", "San José de Guanipa", "San Mateo", "Santa Ana", "Valle de Guanape"),
    "Apure": ("Achaguas", "Biruaca", "Elorza", "Guasdualito", "San Juan de Payara"),
    "Aragua": ("Barbacoas", "Camatagua", "Colonia Tovar", "El Consejo", "El Limón", "Las Tejerías",
        "Ocumare de la Costa", "Palo Negro", "San Casimiro", "San Sebastián de los Reyes",
        "Santa Cruz de Aragua", "Santa Rita", "Villa de Cura"),
    "Barinas": ("Barinitas", "Barrancas", "Ciudad Bolivia", "Ciudad de Nutrias", "El Cantón", "Obispos",
        "Sabaneta", "Santa Bárbara de Barinas", "Socopó"),
    "Bolívar": ("Caicara del Orinoco", "Ciudad Piar", "El Callao", "El Palmar", "Guasipati", "Maripa",
        "Santa Elena de Uairén"),
    "Carabobo": ("Bejuma", "Güigüe", "Los Guayos", "Mariara", "Montalbán", "Morón", "San Joaquín",
        "Tocuyito"),
    "Cojedes": ("El Baúl", "El Pao", "Las Vegas", "Macapo", "Tinaco", "Tinaquillo"),
    "Delta Amacuro": ("Curiapo", "Pedernales", "Sierra Imataca"),
    "Falcón": ("Cabure", "Capatárida", "Chichiriviche", "Churuguara", "Dabajuro", "Jacura",
        "La Cruz de Taratara", "La Vela de Coro", "Mene de Mauroa", "Mirimire", "Palmasola", "Pedregal",
        "Pueblo Nuevo", "Puerto Cumarebo", "San Juan de los Cayos", "San Luis", "Santa Cruz de Bucaral",
        "Santa Cruz de Los Taques", "Tocópero", "Urumaco", "Yaracal"),
    "Guárico": ("Altagracia de Orituco", "Camaguán", "Chaguaramas", "El Socorro", "El Sombrero", "Guayabal",
        "Las Mercedes", "San José de Guaribe", "Santa María de Ipire", "Tucupido", "Zaraza"),
    "Lara": ("Duaca", "El Tocuyo", "Quíbor", "Sanare", "Sarare", "Siquisique"),
    "Miranda": ("Baruta", "Carrizal", "Caucagua", "Chacao", "Cúa", "Cúpira", "El Hatillo", "Mamporal",
        "Ocumare del Tuy", "Petare", "Río Chico", "San Antonio de los Altos", "San Francisco de Yare",
        "San José de Barlovento", "Santa Lucía", "Santa Teresa del Tuy"),
    "Monagas": ("Aguasay", "Aragua de Maturín", "Barrancas del Orinoco", "Caicara de Maturín", "Caripe",
        "Caripito", "Punta de Mata", "Quiriquire", "San Antonio de Capayacuar", "Temblador", "Uracoa"),
    "Mérida": ("Arapuey", "Aricagua", "Bailadores", "Canaguá", "Ejido", "Guaraque", "La Azulita",
        "Lagunillas", "Mucuchíes", "Nueva Bolivia", "Pueblo Llano", "Santa Cruz de Mora",
        "Santa Elena de Arenales", "Santa María de Caparo", "Santo Domingo", "Tabay", "Timotes", "Torondoy",
        "Tucaní"),
    "Nueva Esparta": ("Boca de Río", "El Valle", "La Plaza de Paraguachí", "Punta de Piedras",
        "San Juan Bautista", "San Pedro de Coche"),
    "Portuguesa": ("Agua Blanca", "Biscucuy", "Boconoíto", "Chabasquén", "El Playón", "Guanarito", "Ospino",
        "Papelón", "San Rafael de Onoto", "Villa Bruzual"),
    "Sucre": ("Araya", "Cariaco", "Casanay", "Cumanacoa", "El Pilar", "Güiria", "Irapa", "Marigüitar",
        "Río Caribe", "San Antonio del Golfo", "San José de Areocuar", "Tunapuy", "Yaguaraparo"),
    "Trujillo": ("Betijoque", "Boconó", "Campo Elías", "Carache", "Chejendé", "El Dividive", "El Paradero",
        "Escuque", "La Quebrada", "Monte Carmelo", "Motatán", "Pampanito", "Pampán", "Sabana Grande",
        "Sabana de Mendoza", "Santa Apolonia", "Santa Isabel"),
    "Táchira": ("Abejales", "Capacho Nuevo", "Capacho Viejo", "Coloncito", "El Cobre", "La Fría",
        "La Grita", "La Tendida", "Las Mesas", "Lobatera", "Michelena", "Pregonero", "Queniquea", "Rubio",
        "San Josecito", "San José de Bolívar", "San Rafael del Piñal", "San Simón", "Santa Ana de Táchira",
        "Seboruco", "Táriba", "Umuquena", "Ureña"),
    "Yaracuy": ("Aroa", "Boraure", "Chivacoa", "Cocorote", "Farriar", "Guama", "Nirgua", "Sabana de Parra",
        "San Pablo", "Urachiche", "Yaritagua", "Yumare"),
    "Zulia": ("Bachaquero", "Bobures", "Casigua El Cubo", "El Chivo", "El Toro", "Encontrados",
        "La Concepción", "La Villa del Rosario", "Los Puertos de Altagracia", "Machiques",
        "San Carlos del Zulia", "San Francisco", "San Rafael del Moján", "San Timoteo", "Sinamaica",
        "Tía Juana"),
}
_SEAT_ALIASES = {"Santa Elena de Uairén": ("santa elena",), "Casigua El Cubo": ("casigua",),
                 "San Rafael del Moján": ("el mojan",),
                 "Puerto Cumarebo": ("pto cumarebo",), "Ocumare del Tuy": ("ocumare",)}
# Two different towns share "Santa Bárbara"; only the full names are recognized.
CITIES += (City("Santa Bárbara del Zulia", "Zulia", ("santa barbara de zulia",)),)
CITIES += tuple(City(n, s, _SEAT_ALIASES.get(n, ())) for s, names in _SEATS.items() for n in names)


def plain(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in nfkd if not unicodedata.combining(c)).lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", text)).strip()


_INDEX: dict[str, City] = {}
for _city in CITIES:
    for _key in (_city.name, *_city.aliases):
        _INDEX.setdefault(plain(_key), _city)
# "Centro de X" is a downtown zone, not all of X, so it is never read as the whole city.
_PREFIX = re.compile(r"^(?:la ciudad de|ciudad de)\s+")
_SCAN = re.compile(r"(?<![a-z0-9])(" + "|".join(sorted(map(re.escape, _INDEX), key=len, reverse=True)) + r")(?![a-z0-9])")


def find_city(value: str) -> City | None:
    """The Venezuelan city that `value` names as a whole ("lecheria", "PLC", "Caracas, Venezuela")."""
    key = plain(value)
    key = re.sub(r"\s+(?:venezuela|vzla|vnzla)$", "", key)
    key = _PREFIX.sub("", key)
    return _INDEX.get(key)


def cities_in(text: str) -> list[City]:
    """Every city named inside longer text ("Ciudad Guayana, Pto Ordaz", "delivery a PLC")."""
    return [_INDEX[m[1]] for m in _SCAN.finditer(plain(text))]


def canonical(value: str) -> str:
    """Canonical spelling of a known city; anything else is returned as given."""
    city = find_city(value)
    return city.name if city else value


_WHERE = re.compile(r"\b(?:en\s+)?(?:qu[eé]|cu[aá]l)\s+ciudad\s+(?:queda|est[aá]|es|son|se\s+encuentra)n?\b|\bd[oó]nde\s+(?:queda|est[aá]|se\s+ubica|se\s+encuentra)n?\b", re.I)
_SUBJECT_FILLER = {"el", "la", "los", "las", "de", "del", "y", "ese", "esa", "eso", "esos", "esas", "este", "esta", "esto", "estos", "estas", "local", "restaurante", "sede",
                   "exactamente", "ahora", "entonces", "eso", "me", "sabes", "oye", "por", "favor", "mismo", "dime"}


def asks_location(text: str) -> bool:
    """"¿En qué ciudad queda?" asks where a business is; it never names a city."""
    return bool(_WHERE.search(text or ""))


def location_subject(text: str) -> str:
    """What a location question asks about, "" when it refers back ("¿En qué ciudad queda?")."""
    rest = plain(_WHERE.sub(" ", text or ""))
    return " ".join(w for w in rest.split() if w not in _SUBJECT_FILLER)


def where_reply(restaurant) -> str:
    """Where a catalog business works, only from the delivery zones it registered."""
    from .delivery import zones_of
    names = [z["name"] for z in zones_of(restaurant)]
    if not names:
        return f"No tengo la ubicación de {restaurant.name}."
    where = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " y " + names[-1]
    return f"{restaurant.name} hace delivery a {where}. No tengo su dirección exacta."


def zones_for_city(zones: list[dict], city: City) -> list[dict]:
    return [z for z in zones if find_city(z["name"].split(" · ", 1)[0]) == city]


async def covering(db, city: str) -> list[tuple]:
    """(restaurant, zones) for every catalog business whose own delivery zones include `city`.
    Internal test businesses ("Prueba ...") are never offered."""
    from .delivery import zones_of
    from .models import Restaurant
    target = find_city(city)
    if not target:
        return []
    from .visibility import public_condition
    rows = (await db.execute(select(Restaurant).where(public_condition())
                             .order_by(Restaurant.id))).scalars().all()
    out = []
    for r in rows:
        zones = zones_for_city(zones_of(r), target)
        if zones:
            out.append((r, zones))
    return out


async def covers(db, restaurant, city: str) -> bool:
    return any(r.id == restaurant.id for r, _ in await covering(db, city))


def _fee(amount: float, currency: str) -> str:
    symbol = "€" if currency == "EUR" else "$"
    return "sin costo" if not amount else symbol + f"{amount:.2f}".replace(".", ",")


async def local_options(db, city: str, phone: str = "", fees: bool = False, only=None) -> str:
    """Businesses that registered delivery to `city`. Visible businesses with NO zones registered
    at all are listed too, marked as coverage to confirm: unknown data must not read as absent,
    and the local confirms coverage and cost when approving the order (docs/CITY_LISTING.md).
    A business with zones registered for other cities stays out: its own data says where it delivers.
    The offered names are remembered as the current topic so "Y nacional?" right after is read in context.
    The delivery fee is shown only when asked (`fees`); otherwise it comes up while building the order."""
    hits = await covering(db, city)
    if only is not None:
        hits = [(r, z) for r, z in hits if r in only]
    target = find_city(city)
    if not target:
        return ""  # A city outside the knowledge base keeps the no-verified-filter reply.
    from .delivery import zones_of
    from .models import Restaurant
    from .visibility import public_condition
    pool = only if only is not None else (await db.execute(
        select(Restaurant).where(public_condition()).order_by(Restaurant.id))).scalars().all()
    unconfirmed = [r for r in pool
                   if all(r.id != h.id for h, _ in hits) and not zones_of(r)]
    if not hits and not unconfirmed:
        return ""
    name = target.name
    if phone:
        from . import memory
        offered = [r for r, _ in hits] + unconfirmed
        await memory.set_topic(db, phone, "recomendación de locales: " + ", ".join(r.name for r in offered))
    lines = "\n".join(f"• *{r.name}*" + (" — " + "; ".join(
        f"delivery a {z['name']} ({_fee(z['fee'], r.currency)})" for z in zones
    ) if fees else "") for r, zones in hits)
    unsure = "\n".join(f"• *{r.name}*" for r in unconfirmed)
    if hits:
        text = f"En {name} te puedo atender con estos locales:\n{lines}"
        if unconfirmed:
            text += (f"\n\nTambién están en el catálogo, sin delivery a {name} confirmado todavía "
                     f"(el local confirma cobertura y costo al aprobar el pedido):\n{unsure}")
    else:
        text = (f"En {name} no tengo locales con delivery confirmado. Estos están en el catálogo "
                f"sin delivery a {name} confirmado todavía (el local confirma cobertura y costo "
                f"al aprobar el pedido):\n{unsure}")
    example = hits[0][0].name if hits else unconfirmed[0].name
    return text + f"\n\n¿Cuál te provoca? Escríbeme, por ejemplo, «quiero pedir en {example}» y arrancamos."
