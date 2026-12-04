# SeniorLife

**Projecte d'Enginyeria del Programari · UAB · Curs 2026–2027**

**Equip:** Gonzalo & Co. · **Clients:** Carla Qurban, Joan Protasio i Marc Castelló

SeniorLife és una proposta per combatre la soledat no desitjada de la gent gran, fomentar les relacions socials i facilitar el seguiment de la salut mitjançant dispositius wearables. Aquest repositori centralitza els lliurables del projecte i l'estat de treball de l'equip.

El projecte s'organitza amb metodologia **Agile/Scrum en tres sprints**. Les fites principals són el **4 de desembre** i el **18 de desembre de 2026**. L'estat d'aquesta pàgina s'ha actualitzat el **4 de desembre de 2026**.

## Prototip executable — Foundation

Primera fase implementada: accés de pacient i metge, perfil persistent amb SQLite i inici amb les sis entrades de P10. Salut i Medicació estan previstes per a V1 i encara no són operatives; les altres quatre entrades indiquen «Pròximament». Avisos mostra explícitament l'estat pendent. No s'ha iniciat la fase 2.

Requereix **Python 3.13**. L'entorn `.venv` ja està preparat en aquesta còpia. En una còpia nova, abans de l'arrencada:

```powershell
python3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

Ordres d'arrencada des de PowerShell (no cal activar l'entorn ni canviar la política d'execució):

```powershell
Set-Location 'C:\Users\alfon\Desktop\UNI\3r curs\Enginyeria del Programari\Projecte\SeniorLife'
$env:SENIORLIFE_SECRET_KEY = (& .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))")
.\.venv\Scripts\python.exe -m flask --app src.app:create_app db upgrade
.\.venv\Scripts\python.exe -m scripts.seed_demo
.\.venv\Scripts\python.exe -m flask --app src.app:create_app run --host 127.0.0.1 --port 5000
```

Obriu [SeniorLife local](http://127.0.0.1:5000). El servidor és de desenvolupament local; debug desactivat. Per aturar-lo en una consola pròpia: `Ctrl+C`. Una nova clau invalida les sessions anteriors però conserva els perfils. La base és `instance/seniorlife.sqlite`, exclosa de Git; les migracions l'actualitzen sense reinicialitzar-la. `.env.example` documenta les variables, però no es carrega automàticament. Opcionalment, `SENIORLIFE_DATABASE_URL` permet indicar una altra URI SQLite absoluta.

Tots els comptes són ficticis. **Contrasenya comuna: `SeniorLifeDemo!13`**.

| Rol | Compte | Assignació |
| --- | --- | --- |
| Pacient | `pacient.a@example.test` | Maria Garcia → Joan Soler |
| Metge | `metge.a@example.test` | Joan Soler |
| Pacient | `pacient.b@example.test` | Pere Vidal → Laia Roca |
| Metge | `metge.b@example.test` | Laia Roca |

El seed és idempotent: no substitueix perfils, hashes ni assignacions existents; una col·lisió incompatible avorta tota la transacció. Les contrasenyes públiques són només per a aquesta demostració local. No hi ha registre públic ni recuperació de contrasenya.

Verificació des de l'arrel del repositori:

```powershell
.\.venv\Scripts\python.exe -m pytest --cov=src/app --cov-report=term-missing
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m pip check
```

Els tests usen SQLite temporal, CSRF real i un rellotge fix. Inclouen migració des de zero, permisos, restriccions, reintents del seed i persistència després d'una nova instància. Les versions d'execució i desenvolupament estan fixades als dos requirements. Bootstrap 5.3.8 i Lucide 0.468.0 es distribueixen localment amb les seves llicències, sense CDN en executar l'aplicació.

Recorregut de prova personal: entrar amb cada rol → obrir El meu perfil → editar i desar → sortir i tornar a entrar → comprovar les dades → editar sense desar i cancel·lar → tornar a Inici i Avisos. La revisió visual en navegador queda pendent: Computer Use no ha pogut identificar l'URL de Brave i ha aturat l'automatització. Els resultats i la traçabilitat són a [ROADMAP.md](ROADMAP.md).

## Enllaços ràpids

- [Tauler Scrum de Trello](https://trello.com/invite/b/6b09e92a03ee4d2b5cd13ed0/ATTI38d30c1889aa0e0db390f9f19bcd0e8d6796EA5A/scrum-board-seniorlife)
- [Proposta de servei i compromís](docs/00-commitment/Proposta_de_Servei_i_Comprom%C3%ADs_de_Entrega_Gonzalo%26Co.pdf) · [Còpia de lliurament](releases/Proposta_de_Servei_i_Comprom%C3%ADs_de_Entrega_Gonzalo%26Co.pdf)
- [Requisits, conflictes i dependències](docs/01-requisits/Requisits,%20conflictes%20i%20depend%C3%A8ncies.pdf)
- [Cas d'ús P4](docs/02-casos-us/Pregunta%204.pdf) · [Cas d'ús P5](docs/02-casos-us/Pregunta%205.pdf)
- [Diagrama d'activitat P6](docs/03-diagrames-dinamics/Diagrames%20d'activitat-P6.pdf) · [Diagrama de seqüència P7](docs/03-diagrames-dinamics/Diagrames%20de%20seq%C3%BC%C3%A8ncia.pdf)
- [Model de domini P8](docs/04-model-domini/DiagramaClasses-P8.png) · [Model de domini P9](docs/04-model-domini/DiagramaClasses-P9.png)
- [Wireframes P10](docs/05-disseny-ui/Wireframes-P10.pdf) · [Prototip P11 (`src/`)](src/)

## Estat en viu dels lliurables

Les dates i els autors de la taula es basen en `git log --follow`; les hores són les registrades per Git en zona **UTC+01:00**. P1, P2, P3a i P3b es documenten al mateix PDF de requisits. 

| Lliurable | Document / ubicació | Estat | Autor/s (segons Git) | Data d'addició / darrera modificació |
|---|---|---|---|---|
| P1 | [Requisits](docs/01-requisits/Requisits,%20conflictes%20i%20depend%C3%A8ncies.pdf) | ✅ Completat | Gonzalo Maurín (addició i darrera modificació) | 28/11/2026 11:30:00 / 28/11/2026 17:39:44 |
| P2 | [Requisits](docs/01-requisits/Requisits,%20conflictes%20i%20depend%C3%A8ncies.pdf) | ✅ Completat | Gonzalo Maurín (addició i darrera modificació) | 28/11/2026 11:30:00 / 28/11/2026 17:39:44 |
| P3a | [Requisits](docs/01-requisits/Requisits,%20conflictes%20i%20depend%C3%A8ncies.pdf) | ✅ Completat | Gonzalo Maurín (addició i darrera modificació) | 28/11/2026 11:30:00 / 28/11/2026 17:39:44 |
| P3b | [Requisits](docs/01-requisits/Requisits,%20conflictes%20i%20depend%C3%A8ncies.pdf) | ✅ Completat | Gonzalo Maurín (addició i darrera modificació) | 28/11/2026 11:30:00 / 28/11/2026 17:39:44 |
| P4 | [Pregunta 4](docs/02-casos-us/Pregunta%204.pdf) | ✅ Completat | Ferran Torner (addició i darrera modificació) | 28/11/2026 10:58:34 / 28/11/2026 10:58:34 |
| P5 | [Pregunta 5](docs/02-casos-us/Pregunta%205.pdf) | ✅ Completat | Yuehan Lin (addició i darrera modificació) | 28/11/2026 18:17:42 / 28/11/2026 20:24:56 |
| P6 | [Diagrames d'activitat](docs/03-diagrames-dinamics/Diagrames%20d'activitat-P6.pdf) | ✅ Completat | Ferran Torner (addició); Yuehan Lin (darrera modificació) | 28/11/2026 22:52:49 / 29/11/2026 00:34:05 |
| P7 | [Diagrames de seqüència](docs/03-diagrames-dinamics/Diagrames%20de%20seq%C3%BC%C3%A8ncia.pdf) | ✅ Completat | Gonzalo Maurín (addició i darrera modificació) | 28/11/2026 22:35:55 / 28/11/2026 22:35:55 |
| P8 | [Diagrama de classes P8](docs/04-model-domini/DiagramaClasses-P8.png) | ✅ Completat | Héctor Berger (addició i darrera modificació) | 28/11/2026 14:33:04 / 28/11/2026 14:33:04 |
| P9 | [Diagrama de classes P9](docs/04-model-domini/DiagramaClasses-P9.png) | ✅ Completat | Héctor Berger (addició i darrera modificació) | 28/11/2026 14:33:04 / 28/11/2026 14:33:04 |
| P10 | [Wireframes](docs/05-disseny-ui/Wireframes-P10.pdf) | ✅ Completat | Alfons Baiges (addició i darrera modificació) | 28/11/2026 23:45:32 / 29/11/2026 00:32:05 |
| P11 | [Prototip funcional Sprint 3 (`src/`)](src/) | 🚧 Foundation implementada; resta de V1 pendent — entrega 18/12/2026 | Canvis locals sense commit | 04/12/2026 |

## Historial de versions documental

Registre reconstruït dels commits que han afegit o actualitzat la documentació. **Git no registra revisors** per a aquests canvis; per això no se n'atribueix cap. Les versions són una numeració de referència d'aquest historial.

| Versió | Data (UTC+01:00) | Autor/s | Canvis principals | Revisor |
|---|---|---|---|---|
| 0.1 | 28/11/2026 10:58:34 | Ferran Torner | Creació de la Pregunta 4 — casos d'ús. | No consta a Git |
| 0.2 | 28/11/2026 11:19:05 | Alfons Baiges | Estructura inicial del README del projecte. | No consta a Git |
| 0.3 | 28/11/2026 11:20:49 | Alfons Baiges | Descripció del projecte i revisió del README. | No consta a Git |
| 0.4 | 28/11/2026 11:30:00 | Gonzalo Maurín | Primera versió de requisits, conflictes i dependències. | No consta a Git |
| 0.5 | 28/11/2026 14:33:04 | Héctor Berger | Incorporació dels diagrames de classes P8 i P9. | No consta a Git |
| 0.6 | 28/11/2026 17:39:44 | Gonzalo Maurín | Segona versió del document de requisits. | No consta a Git |
| 0.7 | 28/11/2026 18:17:42 | Yuehan Lin | Incorporació del document de la Pregunta 5. | No consta a Git |
| 0.8 | 28/11/2026 20:24:56 | Yuehan Lin | Actualització dels casos d'ús i les descripcions de la Pregunta 5. | No consta a Git |
| 0.9 | 28/11/2026 22:35:55 | Gonzalo Maurín | Incorporació dels diagrames de seqüència P7. | No consta a Git |
| 1.0 | 28/11/2026 22:52:49 | Ferran Torner | Primera versió dels diagrames d'activitat P6. | No consta a Git |
| 1.1 | 28/11/2026 23:45:32 | Alfons Baiges | Incorporació dels wireframes P10. | No consta a Git |
| 1.2 | 29/11/2026 00:32:05 | Alfons Baiges | Substitució del fitxer de wireframes P10. | No consta a Git |
| 1.3 | 29/11/2026 00:34:05 | Yuehan Lin | Actualització dels diagrames d'activitat P6. | No consta a Git |

Els noms d'autor s'han normalitzat a partir dels usuaris Git: `alfons` → Alfons Baiges, `HectorBerger` → Héctor Berger, `FerranTornerUAB` → Ferran Torner, `Jordi-Lin` → Yuehan Lin i `Gonzalo-UAB` → Gonzalo Maurín. 

Actualització local del 04/12/2026, sense commit: implementació Foundation, dependències fixades, migració, seed, tests i instruccions d'arrencada. No modifica l'historial Git documental anterior ni dona per completada la V1.

## Guia ràpida de contribució

- Manteniu el flux acordat: commits petits i freqüents, amb pushes directes a `main`.
- Feu servir missatges semàntics i indiqueu l'àmbit: `docs(P5): ...`, `feat(src): ...`, `fix(src): ...`.
- Després de cada lliurament o modificació rellevant, actualitzeu tant l'estat dels lliurables com l'historial de versions d'aquest README.
