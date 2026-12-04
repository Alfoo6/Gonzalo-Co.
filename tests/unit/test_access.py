import pytest

from src.app.services.access import AccessPolicy
from src.app.services.errors import Forbidden, NotFound


def test_access_uses_persisted_role_and_assignment(services, ids):
    with services["sessions"]() as session:
        for actor in ("pacient.a", "metge.a"):
            patient = AccessPolicy.require_patient_access(session, ids[actor], ids["patient.a"])
            assert patient.id == ids["patient.a"]
        for actor in ("pacient.b", "metge.b"):
            for patient_id in (ids["patient.a"], 999999):
                with pytest.raises(NotFound):
                    AccessPolicy.require_patient_access(session, ids[actor], patient_id)
        with pytest.raises(Forbidden):
            AccessPolicy.require_assigned_doctor(session, ids["pacient.a"], ids["patient.a"])
        with pytest.raises(Forbidden):
            AccessPolicy.require_patient_owner(session, ids["metge.a"], ids["patient.a"])
        with pytest.raises(Forbidden):
            AccessPolicy.require_user(session, 999999)
