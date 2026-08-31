# PlantID2 — Project Review (Aug 2026)

## 1. Description

PlantID2 is a Django 4.2 web app (Django REST Framework + PostgreSQL + AWS S3) built ~3 years ago. A user uploads a photo of a plant; the app identifies the species, assesses its health, and — if the plant is edible — pulls nutrition and recipe data for it.

Flow: `add()` view saves an uploaded image → `Plant.post_save` signal fires → [Plant.id API](https://plant.id) identifies the species and (if unhealthy) diagnoses disease + treatment → if edible, common names are fuzzy-matched (Postgres trigram similarity) against a locally imported ingredient table → [Spoonacular API](https://spoonacular.com) supplies nutrients, properties, flavonoids, caloric breakdown, and recipes for matched ingredients. Everything lands in ~13 relational models and is exposed read-only via DRF `APIView` endpoints keyed on `plant_access_token` / ingredient name.

## 2. Current Status / Blockers

- **No AWS access** (as of Aug 2026): the account/credentials used for the RDS PostgreSQL instance and the S3 bucket (media/static storage) are no longer available. The app as configured in `plantas/settings.py` cannot run or be deployed until either AWS access is restored or the project is repointed to a different database and file storage backend (e.g. local Postgres/SQLite + local filesystem storage, or a different cloud provider). This blocks any local re-run, testing, or further development until resolved.

## 3. Characteristics

**Stack**
- Django 4.2 + DRF, Postgres (with `pg_trgm` for fuzzy matching), AWS S3 (`django-storages`) for media/static, `django-environ`/`python-decouple` for config, Bootstrap 5 + Crispy Forms for the one HTML form (`planta/add.html`).

**Data model** — `Plant` → `Plant_data` (1:1) → `HealthAssessment` (1:1) → `DiseaseSuggestion` (1:many); `Plant_data` → `Ingredient` (1:many) → `NutrientDetail`/`Property`/`Flavonoid`/`CaloricBreakdown`/`WeightPerServing`/`Recepy`→`IngredientRecepy`. Custom user model with profile photo.

**Processing model** — All third-party API calls run **synchronously inside `post_save` signals** (`planta/signals.py`, `api_heath.py`, `api_ingredient.py`, `formulas.py`), not in views. A single image upload can trigger a long chain of blocking HTTP calls (Plant.id → health → disease → N Spoonacular ingredient lookups → recipes per ingredient).

**External dependency** — Two paid, rate-limited third-party APIs (Plant.id, Spoonacular) are the entire intelligence layer; there is no in-house model or ML code anywhere in the repo.

**Observability / testing** — Debugging is done via ~150+ `print()` statements across the signal chain; no structured logging. `tests.py` in both apps is the untouched Django boilerplate (3 lines) — no real test coverage. `testy/` holds ad-hoc API exploration scripts, not a test suite.

**Known rough edges spotted in review**
- `PlantAPIView.delete()` (`planta/views.py:164`) calls `render(request, "home")` — invalid signature/return type for a DRF `APIView`, would raise at runtime.
- Several `CharField`s (e.g. `disease_treatment_chemical`, `disease_treatment_biological`) omit `max_length`.
- Broad `except Exception` blocks around every DB write just `print` and swallow the error — a failed API field mapping fails silently rather than surfacing.
- Fuzzy ingredient matching depends on exact-ish trigram similarity of common names against a manually imported CSV/Excel table (`import_file_data`) — brittle whenever naming conventions differ.
- `PlantAPIView`, `RecepyAPIView` etc. have no auth/permission classes — endpoints are open by access token/name only.

## 4. Next Steps to Improve in the AI Era

**Replace/augment the two black-box vision APIs**
- Plant.id and Spoonacular are now one of several options rather than the only one. A multimodal LLM (e.g. Claude with vision) can do species identification, health/disease triage, and generate a written diagnosis + treatment plan in one call — useful either as a second opinion, a fallback when the paid API quota is exhausted, or to turn the raw structured fields Plant.id already returns into a friendlier, localized explanation for the user.
- Consider a lightweight on-device/edge vision model (e.g. a distilled classifier) for offline field use, with the cloud API as the accuracy fallback — relevant if this is ever used outdoors without reliable connectivity.

**Move off synchronous signals**
- The current design blocks the request thread on a chain of external HTTP calls. Move this to a task queue (Celery/RQ + Redis, or Django-Q) so uploads return immediately and API failures can be retried with backoff instead of silently logged.

**Turn structured data into a conversational assistant**
- All the identification/health/nutrition data is already relational. A natural next step is an LLM agent (RAG over the user's own plant history + treatment knowledge) that answers follow-ups like "why is my tomato plant's leaves curling and what's an organic treatment?" grounded in the stored `DiseaseSuggestion`/`Plant_data` rows, rather than only exposing raw JSON via DRF endpoints.

**Smarter ingredient matching**
- Replace/augment Postgres trigram matching of common names with embedding similarity (`pgvector`) or an LLM-based entity-resolution step — trigram matching on plant common names is a known source of false matches/misses across languages and synonyms.

**Production hygiene that compounds with any AI upgrade**
- Replace `print()` debugging with structured logging + error tracking (Sentry) — essential once calls move to a background queue where nobody is watching stdout.
- Add real automated tests (pytest-django) around the signal chain using recorded API fixtures (already have JSON samples in `testy/`) — needed before safely refactoring identification logic to add an LLM path.
- Add caching/rate-limiting in front of Plant.id/Spoonacular calls — both are paid per-request; an LLM or cached-result layer can cut cost for repeat/similar images.
- Lock down the DRF endpoints with proper permission classes tied to `request.user` / plant ownership (`Plant.user`) instead of trusting access tokens alone.

## 5. Suggested Priority Order

0. Resolve the AWS blocker — repoint `plantas/settings.py` to a reachable database and file storage (restored AWS access, a new provider, or local Postgres/SQLite + local filesystem for development) before anything else can be run or tested.
1. Fix the two concrete bugs (`PlantAPIView.delete`, missing `max_length` fields) — quick, low-risk.
2. Move API calls off the `post_save` signal into a background task with retries + real logging.
3. Add test coverage around the existing identification/health/ingredient pipeline using fixture data, before touching model logic.
4. Layer in an LLM (vision + text) as a second identification/diagnosis path and as the natural-language explainer over existing structured data.
5. Revisit ingredient fuzzy-matching with embeddings once the above is stable.
