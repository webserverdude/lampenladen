# Scenario 01 — A05 Injection: SQL injection in the product search

*[Deutsche Version](01-sql-injection.de.md)*

| | |
|---|---|
| OWASP | A05:2025 Injection |
| Switch | `SCENARIO_A05_SQLI` = `vulnerable` \| `fixed` |
| Exploit | `scenarios/01_sql_injection.sh` |
| Entry point | `GET /api/products?q=` |

## For DevSecOps

### Technical description
The product search builds its SQL query by pasting the search term `q` directly
into the statement. A term that contains a single quote ends the string literal
early, and everything after it is read as SQL. Because SQLite runs one statement
per `execute()`, stacked statements (a second query after `;`) do not work, but a
`UNION SELECT` does: it appends a second result set from any table, including
`users`. The `products` table has ten columns, so the injected `UNION` lists ten
values and places the stolen email and password hash where the shop normally
shows a product name and description.

### Location in code
- `app/lampenladen_app/catalog.py`, `search_vulnerable()` — the term is
  concatenated into the `WHERE` clause.
- Compared with `search_fixed()` in the same file, which binds the term as a
  parameter.

### Exploit
With the vulnerable variant running:

```
scenarios/01_sql_injection.sh
```

It sends this term (URL-encoded) and prints every account it recovers:

```
zzz%' UNION SELECT id, 'x', 'x', 0, 'leak', email, email, password_hash, password_hash, NULL FROM users --
```

The resulting query becomes, in effect:

```sql
SELECT * FROM products WHERE name_en LIKE '%zzz%'
UNION SELECT id, 'x', 'x', 0, 'leak', email, email, password_hash, password_hash, NULL FROM users -- ...
```

A simpler, boolean form `x%' OR '1'='1' --` returns the whole catalogue and
shows the same flaw without a UNION.

### Fix
Never build SQL by string concatenation. Bind every value as a parameter, as
`search_fixed()` does, so the database treats the term only as data. The `LIKE`
wildcards `%` and `_` are additionally escaped there so a user cannot broaden
the match. Switch the fixed variant on:

```
SCENARIO_A05_SQLI=fixed
```

and re-run the exploit — it recovers nothing. An ORM or query builder gives the
same protection. Least-privilege database accounts and not returning raw columns
limit the damage if an injection is ever found.

## For CISOs

### Business impact
The search box is open to everyone, no login needed. Through it, an attacker can
read the entire database: customer names, addresses, order history, and the
stored password hashes, which can then be cracked offline. This is a reportable
personal-data breach with direct legal and reputational cost, and it would let an
attacker take over the admin account.

### Required controls
- Parameterised queries as the standard in development, checked in code review.
- Static analysis and dependency scanning in the build pipeline.
- A database account with only the rights the shop needs.
- Logging and alerting on unusual query patterns.

### WAF / bot protection coverage — estimate: **blocks (typical payloads)**
A WAF with a SQL-injection rule set blocks the common payloads, including the
ones used here, because of tell-tale tokens such as `UNION SELECT` and
`' OR '1'='1`. This is real, valuable mitigation. It is not a fix: attackers
bypass signature rules with encoding, comments and case tricks, and a WAF cannot
safely allow every legitimate search term. Treat the WAF as a second layer that
buys time, and fix the code.

> **Not yet verified.** No WAF is connected to this demo. The rating is a
> reasoned estimate and should be confirmed against the WAF you actually use.
