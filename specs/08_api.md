## FastAPI Endpoint

### POST `/query`

#### Request

```json
{
  "question": "string",
  "session_id": "string"
}
```

#### Response

```json
{
  "answer": "string",
  "sources": ["string"]
}
```

## Error Handling

* 400: invalid input
* 500: internal error

---
