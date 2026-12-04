# SeniorLife — Pla d'implementació incremental

Pla del 04/12/2026 per al lliurament del 18/12/2026. Referències: [AGENTS.md](AGENTS.md), [SPEC.md](SPEC.md) i [ARCHITECTURE.md](ARCHITECTURE.md). L'especificació i l'arquitectura estan aprovades, amb telèfon obligatori per al metge i opcional per al pacient. **Foundation implementada i verificada automàticament el 04/12/2026; revisió visual/humana pendent.** Aquest document ordena el treball; no redefineix els contractes ni el model.

## 1. Prioritat, dependències i estat

El nucli entregable són els **21 requisits I** de SPEC. Els quatre requisits S es reserven a la fase 6, juntament amb millores opcionals tècniques/visuals. Les funcionalitats fora d'abast de SPEC continuen excloses. Les 12 hores del commitment són una estimació de l'equip, no una garantia de temps humà o d'execució de Codex. Es prioritza completar les fases 1–4 aviat i reservar temps per a la fase 5 abans del 18/12; la fase 6 no condiciona l'entrega.

| Fase | Depèn de | Resultat de la fita | Estat inicial / evidència |
| --- | --- | --- | --- |
| 1 — Foundation | Documents aprovats; Python 3.13 verificable | Aplicació navegable amb accés, perfil i identitat visual | Implementada; 40 tests i checks superats. Revisió visual/humana pendent; vegeu §10.1 |
| 2 — Medical workflow | Fase 1 verificada | Registre validable amb medicació i llindars reals | Pendent / sense execució |
| 3 — Medication | Fase 2 verificada | Tractament i preses funcionals sense perdre historial | Pendent / sense execució |
| 4 — Monitoring & alerts | Fases 2–3 verificades | Flux cardíac i alertes completes; tot el nucli I disponible | Pendent / sense execució |
| 5 — Quality & delivery | Fases 1–4 verificades | V1 entregable amb evidències i instruccions reproduïbles | Pendent / sense execució |
| 6 — Optional improvements | Fase 5 completada i autorització explícita per a les ampliacions escollides | Millores seleccionades, sense regressions del nucli | Pendent / no autoritzada encara |

**Dependències que no es poden simular:**

- La fase 1 només necessita User i Patient; no crea registres VALIDATED, wearables ni taules buides dels mòduls futurs.
- La fase 2 incorpora Prescription, PrescriptionRevision i MedicationSchedule, així com VitalSign cardíac i Threshold. La validació comprova una revisió mèdica real de la medicació —o absència explícita— i llindars persistits vàlids. Les propostes s'activen amb vigència real en validar. No hi ha aprovació incondicional ni flags desconnectats de dades i operacions reals.
- La fase 3 amplia aquests components i incorpora MedicationIntake. La preservació històrica és I encara que consultar dies anteriors a la interfície sigui S.
- La fase 4 afegeix dispositiu, consentiment, mesures, alertes i notificacions; reutilitza la configuració de fase 2. VALIDATED mai implica monitoratge actiu automàticament.
- La demo i les migracions creixen amb cada fase: no s'intenten crear fixtures de models encara inexistents. Els comptadors o botons futurs s'ometen o indiquen l'estat pendent, sense dades inventades.

Cada RF citat cobreix el **CA amb el mateix sufix** a SPEC. «Parcial» significa infraestructura o recorregut incomplet: no autoritza marcar el RF/CA com a superat. Les comprovacions d'un requisit ja completat es mantenen a les fases posteriors.

## 2. Protocol comú d'execució

1. Llegir els quatre documents de planificació i les instruccions aplicables.
2. Inspeccionar Git, fitxers, migracions, dependències i comprovacions reals; preservar els canvis existents.
3. Executar exclusivament la fase autoritzada i verificar-ne les dependències; no crear esquelets de fases futures.
4. Implementar funcionalitat i tests significatius conjuntament, amb migracions incrementals i dades fictícies.
5. Executar les comprovacions dins de `.venv`, amb l'intèrpret verificat de Python 3.13.
6. Corregir els errors i repetir els checks afectats; no eliminar ni rebaixar tests perquè passin.
7. Comprovar arrencada al navegador i els fluxos implementats. Indicar clarament les funcions encara pendents.
8. Actualitzar les checklists i l'estat amb evidència: RF/CA, codi i tests corresponents, ordres executades i resultat, migracions, recorregut visual i limitacions. Una tasca no provada continua pendent.
9. Presentar canvis, tests, comprovacions no executades, limitacions i següent fase proposada.
10. **Aturar-se per a revisió humana.** No iniciar la fase següent ni fer commits/push sense autorització explícita.

Comprovacions comunes des de l'arrel, **només després de crear el venv en fase 1**:

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest --cov=src/app --cov-report=term-missing
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m flask --app src.app:create_app db upgrade
.\.venv\Scripts\python.exe -m flask --app src.app:create_app run
```

Les dues últimes ordres usen configuració local amb SECRET_KEY definida fora de Git. Els tests sempre tenen base SQLite aïllada. Un `upgrade` sobre una base buida es prova en un destí temporal separat, sense esborrar la base de la demo. Les execucions reals es registren a §10.1. No s'imposa una quantitat de tests ni un 80% obligatori: es revisen les mancances de negoci, permisos i integritat que la cobertura revela.

## 3. Fase 1 — Foundation

**Objectiu:** aplicació executable al navegador amb accés, perfil i aspecte SeniorLife. **Dependència:** planificació aprovada; localitzar un intèrpret real Python 3.13 i comprovar-ne versió i executable abans d'usar-lo. Si manca, resoldre la disponibilitat del runtime; no substituir-lo silenciosament per una altra versió.

**Cobertura:** RF-M0-01 i RF-M0-03 (CA-M0-01, CA-M0-03). RF-M0-02 / CA-M0-02 parcial: autorització bàsica provada sobre els recursos existents, ampliada fins a fase 4. RF-M0-04 / CA-M0-04 parcial: estructura i etiquetes d'inici; Salut i Medicació encara no són funcionals.

**Tasques:**

- [x] Crear `.venv` amb Python 3.13; preparar requirements d'execució/desenvolupament amb versions compatibles comprovades, inclòs tzdata, i instal·lar-les només al venv.
- [x] Preparar `.gitignore`, `.env.example`, configuració local/test, Pytest, pytest-cov i Ruff; mantenir secrets, SQLite i caches fora de Git.
- [x] Crear Application Factory i inicialitzar SQLAlchemy, Flask-Migrate, Flask-Login i Flask-WTF/CSRF. Preparar sessions, FK SQLite, Clock i UTCInstant necessaris des dels primers models.
- [x] Implementar User, Patient i migració inicial. Aplicar FK/UNIQUE/CHECK, inclòs telèfon obligatori condicionat al rol DOCTOR; format al servei/formulari.
- [x] Preparar seed idempotent de dos metges amb telèfon i dos pacients assignats a metges diferents; només comptes/perfils en aquesta fase.
- [x] Implementar sessió, autorització bàsica al servidor, consulta/edició/cancel·lació de perfil, errors i PRG.
- [x] Crear layout, components, paleta, Bootstrap/Lucide locals i inici per rol segons W1/W16. Salut i Medicació indiquen «Previst per a V1 · encara no operatiu»; les altres quatre entrades, «Pròximament».
- [x] Afegir i executar els primers tests unitaris/integració i les comprovacions comunes; comprovar arrencada i recorregut HTTP dels quatre comptes.
- [ ] Verificar visualment les pantalles al navegador en tauleta/mòbil: intent bloquejat per Computer Use; pendent de prova personal de l'equip.

**Components:** fitxers de dependències/configuració; `src/app/{__init__,config,extensions,persistence,time_utils}.py`; models User/Patient i tipus; serveis auth/profile/access; Blueprints auth/core, formularis, templates/static; `migrations/`, `scripts/seed_demo.py`, `tests/conftest.py` i tests M0. No s'exigeix crear la resta de l'arbre d'ARCHITECTURE encara.

**Tests i sortida:** credencials correctes/incorrectes, logout, CSRF, edició persistent i cancel·lació; nom/telèfon invàlids; metge sense telèfon rebutjat al formulari, servei i CHECK; pacient sense telèfon admès; intents de canviar rol/assignació i d'accedir a perfil aliè denegats; FK/unicitat; aïllament de tests; migració inicial i round-trip UTC.

**Finalització i resultat executable:** aplicació arrencable amb recursos locals, dos rols operatius i perfil persistent, comprovacions superades i mòduls futurs identificats honestament. **Revisió humana:** iniciar sessió amb cada rol, editar/cancel·lar perfil i revisar la pantalla principal. **Retallada possible:** reduir decoració i interaccions JavaScript; conservar layout, accessibilitat bàsica, permisos, CSRF i tests.

## 4. Fase 2 — Medical workflow

**Objectiu:** enviar, revisar i validar el registre amb prerequisits reals. **Dependència:** fase 1 executable i verificada.

**Cobertura:** RF-M1-01, RF-M1-02, RF-M1-03, RF-M1-04, RF-M1-05 i CA-M1-01–05; RF-M4-01 / CA-M4-01 per a la configuració imprescindible. Amplia RF-M0-02. RF-M3-01, RF-M3-02 i RF-M5-01, RF-M5-02 són parcials fins a les fases 3/4.

**Tasques:**

- [ ] Incorporar MedicalRecord/MedicalVisit i migracions; crear DRAFT per als pacients existents sense perdre perfils.
- [ ] Incorporar el mínim real de Prescription/PrescriptionRevision/MedicationSchedule: propostes amb nom/dosi/unitat/horaris, confirmació mèdica i activació amb vigència en validar.
- [ ] Incorporar VitalSign cardíac i Threshold, amb configuració real per pacient, unitat, risc i restriccions. No crear encara Measurement, Alert o Notification.
- [ ] Implementar els quatre passos W8–W11, desar/recuperar esborrany, resum/enviament i bloqueig d'edició del pacient després d'enviar.
- [ ] Crear àrea mèdica inicial W14/detall: només pacients assignats, registres pendents, correccions, medicació i llindars.
- [ ] Implementar visita simulada explícita, petició de proves amb text, resultats i retorn a revisió; centralitzar transicions i reintents.
- [ ] Implementar validació atòmica amb els prerequisits de SPEC; activar les prescripcions preparades i mantenir monitoratge desactivat. Permetre actualitzacions mèdiques posteriors autoritzades.
- [ ] Ampliar seed de manera incremental i executar tests i comprovacions comunes. No presentar encara seguiment de preses ni monitoratge com a operatius.

**Components:** models mèdics i mínim dels de medicació/Threshold/VitalSign; MedicalRecordService, mètodes necessaris de MedicationService i `MonitoringService.configure_threshold`; formularis, Blueprints medical_records/medical, templates del registre/detall, migracions i tests associats.

**Tests i sortida:** esborrany entre sessions; errors d'enviament; revisió i correccions; proves sense motiu/resultats; visita incompleta; medicació sense revisar; llindars absents/invàlids; transicions prohibides; submit/validate repetits sense duplicats; pacient/metge aliè denegats. Comprovar tant tractament preparat com absència explícita de medicació i rollback si falla l'aprovació.

**Finalització i resultat executable:** el pacient envia i el metge assignat valida només amb dades, visita, medicació i llindars vàlids persistits. Salut pot mostrar aquest flux i l'estat pendent del monitoratge. **Revisió humana:** recorregut complet de quatre passos i alternativa de proves; intentar validar amb un prerequisit absent. **Retallada possible:** formularis i detall en una mateixa pantalla i resultats només textuals; no retallar les precondicions ni substituir-les per simulacions provisionals.

## 5. Fase 3 — Medication

**Objectiu:** completar tractament i preses d'avui. **Dependència:** models, activació de revisions i revisió de medicació de fase 2.

**Cobertura:** RF-M3-01, RF-M3-02, RF-M3-03, RF-M3-04 i CA-M3-01–04 complets; amplia el detall de RF-M5-02. RF-M3-05 / CA-M3-05 continua S i no s'implementa aquí.

**Tasques:**

- [ ] Reutilitzar propostes/revisions/horaris existents; completar modificació i retirada de tractament actiu amb la vigència aprovada a ARCHITECTURE §5.3.
- [ ] Incorporar MedicationIntake i migració amb unicitat de prescripció lògica/data/hora i FK corresponents.
- [ ] Implementar consulta de tractament vigent, ocurrències d'avui i pròximes 24 hores, sense escriure en GET ni generar tasques en segon pla.
- [ ] Implementar marcar/desmarcar amb estat desitjat, autorització, data d'avui i presa vençuda; reintents sense duplicats.
- [ ] Preservar revisions passades i reconstruir preses vençudes no registrades, incloses les de tractaments retirats.
- [ ] Implementar W7 i integrar gestió mèdica al detall; activar Medicació a l'inici i mantenir l'etiqueta pendent de Salut fins a completar-la.
- [ ] Ampliar demo i executar tests i comprovacions comunes. No crear encara la pantalla d'historial de dies anteriors.

**Components:** `models/medication.py`, MedicationService, consultes, formularis i Blueprints medication/medical, W7, seed, migracions i tests M3.

**Tests i sortida:** dosis/hores invàlides o repetides; diversos horaris; preses futures/alienes; marcar/desmarcar/repetir; unicitat i FK; canvi de dia i pròximes preses; canvi a mig dia i exactament a l'hora prevista; retirada i preservació de vençudes mai registrades. Regressió de validació de fase 2. Usar FixedClock, sense esperes reals; la bateria DST exhaustiva queda per fase 5.

**Finalització i resultat executable:** pacient consulta i registra preses i metge modifica/retira tractament sense alterar el passat. Els tests comproven l'historial encara que no hi hagi pantalla S. **Revisió humana:** consultar W7, marcar/desmarcar una presa vençuda i comprovar un canvi de pauta mèdic. **Retallada possible:** presentació en llistes i pocs filtres; mantenir revisions, horaris múltiples, preservació i permisos.

## 6. Fase 4 — Monitoring & alerts

**Objectiu:** tancar tot el recorregut cardíac i el nucli imprescindible. **Dependència:** registre VALIDATED amb llindar cardíac real de fase 2; medicació funcional de fase 3.

**Cobertura:** RF-M2-01, RF-M2-02, RF-M2-03 i CA-M2-01–03; RF-M4-01, RF-M4-02, RF-M4-03 i CA-M4-01–03; RF-M5-01, RF-M5-02 i CA-M5-01–02; finalitza RF-M0-04 / CA-M0-04. RF-M0-02 s'exerceix sobre tots els recursos nous.

**Tasques:**

- [ ] Incorporar IoTDevice, ConsentEvent, Measurement, Alert i Notification amb migracions incrementals i restriccions aprovades; reutilitzar Threshold/VitalSign cardíac.
- [ ] Implementar consentiment explícit, activació/desactivació i connexió/desconnexió amb les guardes centralitzades de SPEC; mai reactivar automàticament.
- [ ] Implementar WearableSimulator/ManualWearableSimulator, UUID estable i generació manual normal/anòmala amb valors i unitats vàlids.
- [ ] Implementar recepció i historial cardíac, comparació inclusiva de llindars, Simple Factory d'alerta MEDICAL, Protocol Strategy i estratègia interna de notificació simulada.
- [ ] Desar mesura, alertes i notificacions en una transacció; reintents coincidents sense duplicats i contingut conflictiu rebutjat.
- [ ] Implementar W6, avisos W12, revisió idempotent i integració completa de mesures, alertes i comptadors a W14/detall.
- [ ] Activar Salut a l'inici; conservar les altres quatre entrades «Pròximament». No afegir altres constants, comunicacions externes S o claus temporals.
- [ ] Ampliar seed i demo, executar tests i comprovacions comunes i recórrer el flux complet M0–M5.

**Components:** models de monitoratge/alertes, Monitoring/Measurement/AlertService i consultes; `interfaces/wearable.py`, `interfaces/notification.py`, factory, simulador i Strategy interna; Blueprints health/alerts/medical, W6/W12, migracions i tests M2/M4/M5.

**Tests i sortida:** cada prerequisit absent; retirada de consentiment i desconnexió; reactivació explícita; dispositiu aliè, unitat/valor/instant invàlids; valors als extrems i fora; UUID repetit/conflictiu; una alerta/notificació per episodi/tipus; revisió repetida; errors injectats abans del commit sense files parcials; accés creuat denegat. Les garanties bàsiques d'atomicitat/idempotència es proven ara; l'estrès concurrent queda per fase 5.

**Finalització i resultat executable:** registre → aprovació → consentiment/activació → mesura → alerta/avís → revisió funciona realment amb persistència. Retirar consentiment bloqueja una nova mesura i les alertes associades, conservant el passat. **Revisió humana:** executar aquest recorregut i comprovar que el metge no pot consentir pel pacient. **Retallada possible:** historial tabular i una sola estratègia interna; no eliminar reintents, rollback, permisos o guardes. No presentar variants Strategy S com a completades.

## 7. Fase 5 — Quality & delivery

**Objectiu:** convertir el nucli funcional en una V1 verificable i entregable. **Dependència:** fases 1–4 completes i sense funcions I pendents.

**Cobertura:** revalidació dels **21 RF/CA I**, segons la traçabilitat d'ARCHITECTURE §10 i les fases anteriors; no incorpora requisits funcionals nous.

**Tasques:**

- [ ] Executar tota la suite, revisar cobertura i corregir mancances significatives; executar Ruff i pip check al venv.
- [ ] Auditar lectures/escriptures, assignacions, identificadors manipulats, CSRF i restriccions FK/UNIQUE/CHECK; confirmar persistència després de reiniciar l'aplicació.
- [ ] Provar concurrència amb connexions separades en els casos sensibles: retirada/recepció, UUID repetit i conflictes; verificar rollback/503 o resultat consistent, sense estats parcials.
- [ ] Completar proves UTC/Madrid, microsegons, canvi de dia i DST amb Clock segons la política aprovada, sense planificador general.
- [ ] Aplicar totes les migracions en una base buida, revisar foreign_key_check i verificar instal·lació/seed/arrencada en un entorn temporal net amb els requisits fixats.
- [ ] Revisar pacient i metge en tauleta/mòbil: navegació, contrast, focus/teclat, labels, errors, botons, estats buits i recursos locals; corregir els problemes detectats.
- [ ] Actualitzar README amb ordres exactes verificades, configuració sense secrets reals, comptes ficticis, migracions, tests i recorregut de demostració.
- [ ] Documentar els contractes i patrons realment implementats, actualitzar traçabilitat RF/CA → fitxer/component → test i resultats; distingir disseny previst i evidència real.
- [ ] Preparar dades i guió de demo; documentar funcionalitats S absents, limitacions, checks no executats i incidències pendents; comprovar la Definition of Done.

**Components:** tests transversals/integració, migracions, dependències, README, seed, traçabilitat i correccions dels components afectats. Les actualitzacions de documentació han de descriure la implementació real, sense canviar regles de negoci per justificar errors.

**Finalització i resultat executable:** instal·lació reproduïble des d'un entorn net, suite/checks superats i checklist final satisfeta amb evidències. Una comprovació crítica no executada o un I fallit impedeix declarar la V1 preparada. **Revisió humana:** reproduir arrencada i demo i revisar limitacions abans d'entregar. Preparar l'entrega no autoritza push, publicació o submissió externa. **Retallada possible:** ajornar tota la fase 6 i l'embelliment addicional; no retallar controls d'accés, integritat, historial, comprovacions crítiques ni instruccions d'arrencada.

## 8. Fase 6 — Optional improvements

**Objectiu:** incorporar només les ampliacions escollides explícitament per l'usuari després de la V1 verificada. **Dependències:** fase 5 completada; autorització concreta de què desenvolupar. L'ordre és orientatiu, no obliga a completar tota la llista.

| Ordre | Ampliació | RF / CA o tipus | Components i verificació |
| --- | --- | --- | --- |
| 1 | Temperatura, oxigen, passos i son | RF-M2-04 / CA-M2-04, S | VitalSign/dades, simulador genèric i W6; dominis, unitats, llindars i permisos per constant. |
| 2 | Cuidador i urgències simulats | RF-M4-04 / CA-M4-04, S | Factory, Strategy externa simulada i Notification; urgències HIGH, destinataris ficticis, tres tipus sense duplicats ni xarxa externa. |
| 3 | Historial de medicació de dies anteriors | RF-M3-05 / CA-M3-05, S | Consultes/UI sobre revisions existents; dades històriques correctes i només lectura. |
| 4 | Clau mèdica temporal de 24 h | RF-M4-05 / CA-M4-05, S | Camps/migració i Factory/validació de clau; fronteres temporals amb Clock, clau incorrecta i cap portal extern. No depèn d'implementar alertes externes. |
| 5 | GitHub Actions | Millora tècnica opcional | Workflow amb instal·lació/test/Ruff i versions comprovades; sense secrets ni push no autoritzat. |
| 6 | Docker, si ajuda a la demo | Millora tècnica opcional | Fitxers de contenidor i arrencada reproduïble; no necessari per instal·lar o entregar V1. |
| 7 | Millores visuals complementàries | Millora opcional dins l'abast | Templates/static i revisió responsive/teclat; mantenir navegació P10 i accés funcional. |

**Tasques per a cada ampliació seleccionada:**

- [ ] Confirmar abast autoritzat i dependències; implementar només els components i migracions necessaris.
- [ ] Executar els CA corresponents i regressió del nucli; comprovar arrencada i actualitzar evidències/limitacions.
- [ ] Presentar el resultat a revisió humana i aturar-se abans d'una altra ampliació no autoritzada.

**Finalització i resultat executable:** funcionalitat seleccionada verificada sense regressions; no s'etiqueta com a completada cap variant només dissenyada. **Retallada possible:** ometre íntegrament aquesta fase; la V1 continua entregable. No inclou Activitats, Contactes, Missatges, seguiment familiar o altres funcions excloses.

## 9. Definition of Done de la V1

- [ ] Python 3.13, requisits fixats, configuració i instal·lació/arrencada reproduïbles; dades exclusivament fictícies.
- [ ] Aplicació executable amb persistència SQLite real, migracions provades des de zero i seed idempotent que no sobreescriu dades.
- [ ] Interfície catalana coherent amb P10, recursos locals, navegació usable en tauleta/mòbil i funcions pendents ben identificades.
- [ ] Autenticació/logout, perfil i permisos comprovats per rol i pacient assignat; metge amb telèfon obligatori i pacient amb telèfon opcional.
- [ ] Registre de quatre passos, esborrany, enviament, proves, visita simulada i aprovació definitiva amb medicació/llindars reals.
- [ ] Tractament amb revisions/horaris, preses d'avui, marcar/desmarcar, pròximes preses i preservació de vençudes no registrades.
- [ ] Consentiment, activació explícita, connexió i flux cardíac complet; retirada/desconnexió bloquegen noves mesures/alertes sense eliminar el passat.
- [ ] Alertes mèdiques i notificacions simulades, avisos i revisió amb atomicitat, reintents i restriccions verificats.
- [ ] Tots els 21 RF/CA I tenen evidència significativa en tests superats; cobertura revisada, Ruff i pip check correctes, sense exigir un percentatge arbitrari.
- [ ] Revisió final de permisos, base buida, entorn net, dates/concurrència i pantalles completada; errors crítics corregits.
- [ ] Contractes i patrons realment implementats documentats i traçabilitat a codi/tests actualitzada; variants S absents declarades.
- [ ] README i guió de demo verificats, limitacions i comprovacions no executades documentades; sense secrets/bases locals al repositori.
- [ ] Revisió humana final completada. Els secundaris no són condició d'entrega; cap requisit I incomplet es presenta com a funcional.

## 10. Prompts independents i registre d'evidències

Per iniciar una fase, es pot copiar la fila corresponent. El protocol de §2 forma part de cada prompt; si una dependència no està verificada, cal informar-ne i resoldre-la dins l'abast abans de marcar la fase completa.

| Fase | Prompt d'inici |
| --- | --- |
| 1 | «Executa exclusivament la fase 1 Foundation de ROADMAP.md, seguint AGENTS.md, SPEC.md i ARCHITECTURE.md. Autoritzo crear el venv i instal·lar-hi les dependències necessàries. Verifica, documenta evidències i atura't per revisió; no facis commits/push.» |
| 2 | «Executa exclusivament la fase 2 Medical workflow de ROADMAP.md amb les seves dependències reals de medicació i llindars. Consulta els quatre documents, verifica la fase anterior, executa els checks i atura't per revisió; no facis commits/push.» |
| 3 | «Executa exclusivament la fase 3 Medication de ROADMAP.md reutilitzant les revisions existents. Consulta els quatre documents, verifica prerequisits, preserva l'historial, executa els checks i atura't per revisió; no facis commits/push.» |
| 4 | «Executa exclusivament la fase 4 Monitoring & alerts de ROADMAP.md, limitada al nucli cardíac I. Consulta els quatre documents, verifica prerequisits, executa els checks i atura't per revisió; no facis commits/push.» |
| 5 | «Executa exclusivament la fase 5 Quality & delivery de ROADMAP.md. Consulta els quatre documents, verifica tots els I, prepara l'entrega amb evidències i atura't per revisió; no facis commits/push ni submissió externa.» |
| 6 | «Amb la fase 5 verificada, autoritzo exclusivament aquestes ampliacions de fase 6: [llista explícita]. Consulta els quatre documents, implementa i verifica les seleccionades i atura't per revisió; no facis commits/push.» |

Els prompts són plantilles, **no autorització actual per executar-los**. Després de cada fase, substituir «Pendent» a la taula d'estat només segons el resultat real i afegir un registre breu amb data, abast, ordres/resultats, RF/CA i tests, recorregut executable, limitacions i resultat de la revisió humana. No omplir aquest registre amb resultats previstos.

`Projecte_EP_2627.pdf` encara no és al repositori; es conserva aquesta limitació als documents. Quan estigui disponible, contrastar P11 abans de tancar l'entrega i informar de qualsevol diferència d'abast o criteris, sense redissenyar silenciosament el prototip. La discrepància entre còpies del compromís sobre els rols de l'equip continua pendent i no bloqueja Foundation.

### 10.1 Evidències de Foundation — 04/12/2026

**Abast executat:** exclusivament fase 1, autoritzada explícitament per l'equip. Inspecció inicial: no hi havia aplicació, dependències ni migracions; AGENTS/SPEC/ARCHITECTURE/ROADMAP ja eren fitxers locals sense commit i s'han preservat. S'han consultat els originals pertinents i revisat visualment W1/W16 i P8. Cap original ni `releases/` modificat.

**Entorn:** Python **3.13.14**, executable verificat i `.venv` creat amb el Python 3.13 de Microsoft Store. Aquest executable exigeix execució fora del sandbox de Codex en aquest ordinador; les instal·lacions i totes les execucions Python posteriors s'han fet amb `.venv\Scripts\python.exe`, sense instal·lacions globals. Dependències directes i transitives fixades a `requirements.txt` i `requirements-dev.txt` i instal·lació d'aquests fitxers comprovada. Bootstrap **5.3.8** i Lucide **0.468.0**, recursos i llicències locals.

**Implementació:** Application Factory i registre concret de serveis/sessions/Clock; User/Patient i `UTCInstant` amb microsegons enters; SQLite amb `autocommit=False`, timeout i FK en cada connexió; migració `ca307be97c99`; AuthService, ProfileService i AccessPolicy amb DTOs sense càrregues ORM pendents. Login/logout POST amb hash i CSRF; perfil propi, validacions i cancel·lació GET, PRG 303 i errors en català. Correu/rol/assignació fora del contracte editable; els camps manipulats s'han denegat. No s'ha creat cap model o ruta clínica de fases futures.

| RF / CA | Estat real | Codi i evidència |
| --- | --- | --- |
| RF-M0-01 / CA-M0-01 | Superat | `services/auth.py`, `controllers/auth.py`; `tests/integration/test_auth.py`: dos rols, credencials, hash, CSRF, logout i redireccions locals. |
| RF-M0-03 / CA-M0-03 | Superat | `services/profile.py`, `forms/profile.py`, `controllers/core.py`; `tests/integration/test_profile.py`: edició persistent amb nova app/sessió, cancel·lació, errors, dates i telèfon segons rol; CHECK mèdic provat a `test_persistence.py`. |
| RF-M0-02 / CA-M0-02 | Parcial, segons fase | `services/access.py`; `tests/unit/test_access.py` i `test_profile.py`: propietat, dos metges/pacients, assignació, perfil aliè/inexistent, camps manipulats i XSS. No s'ha provat cap recurs mèdic encara inexistent. |
| RF-M0-04 / CA-M0-04 | Parcial, segons fase | `templates/core/`, `templates/components/`, `static/`; `test_navigation.py`: sis entrades, quatre «Pròximament», dos mòduls V1 pendents, navegació comuna i recursos locals. Revisió visual final pendent. |

**Execucions i resultats:** totes les ordres Python següents amb el prefix `.\.venv\Scripts\python.exe` des de l'arrel.

- `-m pytest --cov=src/app --cov-report=term-missing`: **40 passed**, **97%** (423 instruccions, 13 no cobertes), última execució 34,87 s. Serveis de perfil/accés/autenticació coberts al 100%; resten principalment branques defensives d'errors. No s'ha imposat un llindar artificial.
- `-m ruff check .`: **All checks passed**. `-m ruff format --check .`: **42 files already formatted** a la comprovació final.
- `-m pip check`: **No broken requirements found**.
- `-m flask --app src.app:create_app db upgrade`: migració aplicada a la demo. El test `test_initial_migration_empty_database` l'aplica en una base temporal buida, reexecuta upgrade i comprova taules, CHECK, FK i `PRAGMA foreign_key_check` buit. `db check`: **No new upgrade operations detected**.
- `-m scripts.seed_demo`: quatre comptes creats; reexecució i preservació de dades/hashes i col·lisions incompatibles provades a `test_persistence.py`. Ambdós pacients sense consentiment i sense monitoratge actiu.
- `-m flask --app src.app:create_app run --host 127.0.0.1 --port 5000`: arrencada correcta amb debug desactivat. Comprovació HTTP real dels quatre comptes: login → inici correcte → perfil → estat d'avisos → recursos locals 200 → logout → perfil redirigit a login. La persistència després d'una nova instància es verifica contra SQLite al test de perfil.
- `git check-ignore`: `.venv`, `instance/seniorlife.sqlite`, `tmp` i cobertura exclosos. `git diff --check`: sense errors. Cap commit ni push.

**Pantalles:** layout tablet-first amb paleta d'AGENTS, textos grans, focus visible, salt al contingut, icones amb text i botons de 52 px o més. Manté la disposició de les sis entrades W1 i la navegació comuna, sense comptadors o dades mèdiques inventades. W16 s'adapta al perfil bàsic aprovat, sense preferències, privacitat/monitoratge ni registre mèdic funcional de fases futures. L'estructura, el renderitzat Jinja i els recursos s'han verificat per HTTP; això no equival a una revisió visual responsive.

**Limitació de verificació visual:** el connector de navegador no estava disponible. L'intent posterior amb Brave mitjançant Computer Use ha estat aturat per l'eina perquè no podia identificar l'URL actual amb prou confiança per aplicar la seva política. No s'ha continuat l'automatització ni s'ha donat per revisada cap pantalla renderitzada en navegador. Queden pendents la prova personal en tauleta/mòbil, el focus amb teclat i la revisió humana. El recorregut i les ordres exactes són al README.

**Resultat i límit:** Foundation implementada i comprovacions automàtiques/HTTP superades; preparada per a prova personal. No hi ha desviacions funcionals de l'abast aprovat. La revisió visual/humana continua pendent i no s'ha iniciat la fase 2. Continuen pendents l'enunciat P11 i la discrepància documental del commitment ja descrits al pla.
