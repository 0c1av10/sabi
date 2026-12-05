from datetime import timedelta
import pytest
from app import concierge, conversation_focus as focus, memory
from app.models import utcnow


async def test_focus_is_kept_for_a_long_gap(Session):
    now = utcnow()
    async with Session() as db:
        await focus.save(db, '111', domain='restaurant', entity='NACIONAL Restaurante', city='Lechería', now=now)
    async with Session() as db:
        row = await focus.get(db, '111', now=now + timedelta(hours=3))
        assert row.entity == 'NACIONAL Restaurante' and row.city == 'Lechería'


async def test_note_remembers_when_the_person_last_wrote(Session):
    async with Session() as db:
        first = await memory.note(db, '111', 'Hola')
        assert first.seen_before is None
    async with Session() as db:
        again = await memory.note(db, '111', 'Quiero pedir en NACIONAL')
        prev = again.seen_before
        assert prev is not None and utcnow() - prev < timedelta(minutes=1)
        await memory.note(db, '111', topic='comida')
        assert (await memory.get(db, '111')).seen_before == prev


@pytest.mark.parametrize('body', ['Gracias', 'muchas gracias!', 'Ok gracias', 'listo, gracias sabi'])
async def test_thanks_gets_a_warm_short_reply(Session, body):
    async with Session() as db:
        await memory.note(db, '111', 'Me llamo Ana')
        text, welcome = await concierge.reply(db, body, '111')
        assert text == '¡De nada, Ana! Aquí estoy si necesitas algo más.' and not welcome


async def test_customer_replies_avoid_internal_wording(Session):
    async with Session() as db:
        text = await concierge.recommendations(db, body='Quiero comida en Valencia')
        assert 'Valencia' in text and 'verificad' not in text and 'filtro' not in text
