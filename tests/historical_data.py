"""Historical SQL fixture independent of today's ORM columns and defaults."""

from sqlalchemy import text


def seed_phase2(connection):
    commands = [
        "INSERT INTO user (id,email,password_hash,role,name,phone,created_at) VALUES "
        "(1,'doctor@demo.test','hash-conservat','DOCTOR','Metge editat','123456789',1),"
        "(2,'patient@demo.test','hash-pacient','PATIENT','Pacient editat',NULL,2)",
        "INSERT INTO patient (id,user_id,doctor_id) VALUES (1,2,1)",
        "INSERT INTO medical_record (id,patient_id,status,no_known_diseases,no_medication,"
        "planned_visit_at,data_reviewed,medication_reviewed,submitted_at,"
        "validated_at,validated_by_id) "
        "VALUES (1,1,'VALIDATED',1,1,100,1,1,10,20,1)",
        "INSERT INTO medical_visit (id,record_id,doctor_id,scheduled_at,status,completed_at) "
        "VALUES (1,1,1,100,'COMPLETED',20)",
        "INSERT INTO prescription (id,patient_id,status,created_at) VALUES (1,1,'ACTIVE',20)",
        "INSERT INTO prescription_revision "
        "(id,prescription_id,revision_number,name,dose,dose_unit,valid_from) "
        "VALUES (1,1,1,'Tractament conservat',1.5,'unitats fictícies',20)",
        "INSERT INTO medication_schedule (revision_id,minute_of_day) VALUES (1,480),(1,1200)",
        "INSERT INTO threshold (patient_id,vital_sign_id,minimum,maximum,risk) "
        "VALUES (1,1,60,100,'LOW')",
    ]
    for sql in commands:
        connection.execute(text(sql))


def snapshot_columns(connection, tables):
    """Record all original columns, including values not exposed in the UI."""
    from sqlalchemy import inspect

    return {
        table: ",".join(f'"{c["name"]}"' for c in inspect(connection).get_columns(table))
        for table in tables
    }


def snapshot_rows(connection, columns):
    return {
        table: connection.execute(text(f'SELECT {fields} FROM "{table}" ORDER BY id')).all()
        for table, fields in columns.items()
    }
