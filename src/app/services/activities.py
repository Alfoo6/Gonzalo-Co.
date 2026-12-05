from sqlalchemy import func, select

from ..models import Activity, GroupMembership, InterestGroup
from ..models.activities import InterestCategory
from .access import AccessPolicy
from .errors import InvalidData, NotFound

# Labels and icons are presentation metadata; categories themselves are constrained in SQLite.
CATEGORIES = {
    InterestCategory.WALKING: ("Passejades", "footprints"),
    InterestCategory.READING: ("Lectura", "book-open"),
    InterestCategory.EXERCISE: ("Gimnàstica suau", "activity"),
    InterestCategory.ART: ("Pintura", "palette"),
    InterestCategory.GAMES: ("Jocs de taula", "dices"),
    InterestCategory.MUSIC: ("Música", "music"),
    InterestCategory.GARDENING: ("Jardineria", "sprout"),
}


def membership_for(session, patient_id, group_id):
    return session.scalar(
        select(GroupMembership).where(
            GroupMembership.patient_id == patient_id, GroupMembership.group_id == group_id
        )
    )


def activity_view(activity, group):
    return dict(
        id=activity.id,
        group_id=group.id,
        group_name=group.name,
        name=activity.name,
        description=activity.description,
        at=activity.starts_at,
        location=activity.location,
        icon=CATEGORIES[group.category][1],
    )


class ActivityService:
    """Owner-only group discovery and membership, independent of clinical state.

    Reads materialize plain views and never write. Commands commit once or roll back;
    repeated desired states preserve dates and the unique patient/group pair.
    """

    def __init__(self, sessions, clock):
        self.sessions, self.clock = sessions, clock

    def _group_view(self, session, group, patient_id):
        membership = membership_for(session, patient_id, group.id)
        return dict(
            id=group.id,
            name=group.name,
            description=group.description,
            category=group.category,
            category_label=CATEGORIES[group.category][0],
            icon=CATEGORIES[group.category][1],
            joined=membership is not None and membership.left_at is None,
            participants=session.scalar(
                select(func.count(GroupMembership.id)).where(
                    GroupMembership.group_id == group.id, GroupMembership.left_at.is_(None)
                )
            ),
        )

    def groups(self, actor_id, patient_id, *, query="", category="", mine=False):
        """Literal, case-insensitive name/description search combined with category."""
        with self.sessions() as session:
            AccessPolicy.require_patient_owner(session, actor_id, patient_id)
            if not isinstance(query, str) or len(query) > 120:
                raise InvalidData({"query": "Escriu una cerca de fins a 120 caràcters."})
            if category and category not in CATEGORIES:
                raise InvalidData({"category": "Tria una de les categories disponibles."})
            statement = select(InterestGroup)
            if mine:
                statement = statement.join(GroupMembership).where(
                    GroupMembership.patient_id == patient_id, GroupMembership.left_at.is_(None)
                )
            if category:
                statement = statement.where(InterestGroup.category == category)
            # SQLite lower/LIKE only fold ASCII. The small catalogue uses Python
            # casefold so Catalan accents work too, with literal '%' and '_'.
            needle = query.strip().casefold()
            return [
                self._group_view(session, group, patient_id)
                for group in session.scalars(statement.order_by(InterestGroup.name))
                if needle in group.name.casefold() or needle in group.description.casefold()
            ]

    def detail(self, actor_id, patient_id, group_id):
        with self.sessions() as session:
            AccessPolicy.require_patient_owner(session, actor_id, patient_id)
            group = session.get(InterestGroup, group_id)
            if group is None:
                raise NotFound()
            view = self._group_view(session, group, patient_id)
            view["activities"] = [
                activity_view(activity, group)
                for activity in session.scalars(
                    select(Activity)
                    .where(Activity.group_id == group.id, Activity.starts_at > self.clock.now())
                    .order_by(Activity.starts_at, Activity.id)
                )
            ]
            return view

    def upcoming(self, actor_id, patient_id):
        """All future activities of active memberships, ordered by instant then id."""
        now = self.clock.now()
        with self.sessions() as session:
            AccessPolicy.require_patient_owner(session, actor_id, patient_id)
            return [
                activity_view(activity, group)
                for activity, group in session.execute(
                    select(Activity, InterestGroup)
                    .join(InterestGroup, InterestGroup.id == Activity.group_id)
                    .join(GroupMembership, GroupMembership.group_id == InterestGroup.id)
                    .where(
                        GroupMembership.patient_id == patient_id,
                        GroupMembership.left_at.is_(None),
                        Activity.starts_at > now,
                    )
                    .order_by(Activity.starts_at, Activity.id)
                )
            ]

    def set_membership(self, actor_id, patient_id, group_id, *, joined: bool):
        """P: owner + existing group + boolean. Post: exactly one desired membership.

        Leaving keeps the group/activities and a membership tombstone for the seed.
        The DB unique constraint guards duplicates; lock failures propagate as 503.
        """
        with self.sessions.begin() as session:
            AccessPolicy.require_patient_owner(session, actor_id, patient_id)
            if type(joined) is not bool:
                raise InvalidData({"joined": "Confirma si vols apuntar-te al grup."})
            if session.get(InterestGroup, group_id) is None:
                raise NotFound()
            membership = membership_for(session, patient_id, group_id)
            now = self.clock.now()
            if membership is None:
                if joined:
                    session.add(
                        GroupMembership(patient_id=patient_id, group_id=group_id, joined_at=now)
                    )
            elif joined and membership.left_at is not None:
                membership.joined_at, membership.left_at = now, None
            elif not joined and membership.left_at is None:
                membership.left_at = now
