# Groove Records

An online vinyl record shop. It manages its own records and also shows trips from an independent partner application, Travel Planner. The two applications exchange data only through REST APIs.

| | This application | Partner application |
| --- | --- | --- |
| Name | Groove Records | Travel Planner |
| Student ID | 79792 | 79823 |
| Application | https://groove-records-production.up.railway.app | https://travel-planner.nazarsupertest.win:8443 |
| Local and external data | https://groove-records-production.up.railway.app | https://travel-planner.nazarsupertest.win:8443/explore |
| Repository | https://github.com/79792/groove-records | https://github.com/vistula-team-project-79823-NazarKoldun/cross_api67_travel |

## Features

- Create, view, edit and delete records in the web interface
- Own SQLite database
- Public REST API with JSON responses
- "Our records" shows local data, "Partner trips" shows data from the Travel Planner API
- If the partner is down, slow or returns invalid data, its section shows a message and our records keep working

Built with Python, Flask, SQLite and requests.

## Architecture

```mermaid
flowchart LR
    user([Browser])
    subgraph A["Groove Records (this application)"]
        appA[Flask backend] --> dbA[(SQLite)]
    end
    subgraph B["Travel Planner (partner)"]
        appB[FastAPI backend] --> dbB[(PostgreSQL)]
    end
    user --> appA
    user --> appB
    appA -->|GET /api/public/trips| appB
    appB -->|GET /api/public/records| appA
```

Our backend calls the partner API with a timeout of 2 seconds to connect and 3 seconds to read. The browser never calls the partner API directly. The public API returns only our own records, so the applications do not call each other in a loop.

## REST API

No login is needed. Both applications use the same JSON format:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | string | yes | Identifier in the source application |
| `name` | string | yes | Title |
| `description` | string or null | no | Short text |
| `image_url` | string or null | no | Link to an image |
| `url` | string or null | no | Link to the item in the source application |

### GET /api/public/records

Returns all our records.

```bash
curl https://groove-records-production.up.railway.app/api/public/records
```

```json
[
  {
    "id": "1",
    "name": "Kind of Blue",
    "description": "Miles Davis. Modal jazz recorded in 1959. 139.00 PLN",
    "image_url": "https://groove-records-production.up.railway.app/records/1/cover.svg",
    "url": "https://groove-records-production.up.railway.app/#record-1"
  }
]
```

### GET /api/public/records/{id}

Returns one record in the same format.

```bash
curl https://groove-records-production.up.railway.app/api/public/records/1
```

A missing record returns `404`:

```json
{"detail": "Not found"}
```

### Partner endpoint we use

```bash
curl https://travel-planner.nazarsupertest.win:8443/api/public/trips
```

```json
[
  {
    "id": "15c6d84d-4721-4ce2-8de3-9839e69920dc",
    "name": "Summer in Japan",
    "description": "Two weeks in Tokyo and Kyoto",
    "image_url": null,
    "url": "https://travel-planner.nazarsupertest.win:8443/explore#15c6d84d-4721-4ce2-8de3-9839e69920dc"
  }
]
```

## Running locally

Python 3.11 or newer is required.

```bash
git clone https://github.com/79792/groove-records.git
cd groove-records
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

On Linux and macOS, activate the environment with `source .venv/bin/activate`. Open http://127.0.0.1:5001. The database is created on the first start.

Set `PARTNER_API_URL` to use another partner address.

## Deployment

The application runs on Railway. A volume keeps the SQLite file between deployments, and `railway.json` contains the start command.

## Screenshots

Local and external data:

![Local and external data](docs/integration.png)

Partner API unavailable:

![Partner API unavailable](docs/partner-offline.png)
