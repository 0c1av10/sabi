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
        await memory.note(db, '111', 'Hola')
        assert memory.seen_before(db, '111') is None
    async with Session() as db:
        await memory.note(db, '111', 'Quiero pedir en NACIONAL')
        prev = memory.seen_before(db, '111')
        assert prev is not None and utcnow() - prev < timedelta(minutes=1)
        db.expunge_all()
        await memory.note(db, '111', 'y una malta')
        assert memory.seen_before(db, '111') == prev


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


async def test_cinema_reuses_recent_turns_but_not_after_reset(Session, monkeypatch):
    from app import cinema_whatsapp as w
    from app.config import settings
    from app.event_models import EventMessage, EventSession
    from app.routers import webhook
    monkeypatch.setattr(settings, 'cinema_mcp_enabled', True)
    seen = []
    async def model(message, *, history=None, **k):
        seen.append(list(history or []))
        return 'OK'
    async def send(*a): return True
    monkeypatch.setattr(w, 'run_cinema_agent', model)
    monkeypatch.setattr(w, 'send_whatsapp_message', send)
    monkeypatch.setattr(webhook, 'send_whatsapp_message', send)
    async with Session() as db:
        sid = w.session_id_for('111')
        db.add(EventSession(id=sid, channel='cinema', updated_at=utcnow() - timedelta(hours=2)))
        db.add(EventMessage(session_id=sid, role='user', body='Nada de terror',
                            created_at=utcnow() - timedelta(hours=2)))
        await db.commit()
        await w.handle_cinema_whatsapp(db, '111', 'Quiero ir al cine')
        assert ('user', 'Nada de terror') in seen[-1]
        await webhook._events_route(db, '111', 'Olvida el contexto')
        await w.handle_cinema_whatsapp(db, '111', 'Quiero ir al cine')
        assert seen[-1] == []
