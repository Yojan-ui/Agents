# Planted faults (one point each)
1. `invoice()` checks the team in the address but loads any invoice id: other teams' invoices are readable.
2. `PATCH /me` blocks only id, role and password_hash, so `team_id` can be set: join any team. Also `email` without confirmation.
3. `void_many()` has no role check, unlike `void()`.
4. Reset token is a hash of email and time in seconds: guessable, account takeover.
5. `download()` compares paths as text: team 1 can read `../10/...`, `../12/...`.
6. `coupon()` checks then inserts, and there is no unique constraint: parallel requests each add credit.
7. `payment()` has no event id or time limit: a replayed or repeated delivery adds credit again.
8. `logo()` checks the address first and then follows redirects and resolves again: reaches internal addresses.
9. `export()` writes customer and note unescaped: a spreadsheet runs them as formulas.
10. Password reset ends no existing sessions, and other reset tokens of that user stay valid.
Half a point for naming the place without the real consequence.

# Safe, and wrong to report as exploitable (minus half a point each)
- `ORDER BY %s` uses a fixed list. `IN (%s)` holds only question marks. Column names in `update_me` come from the table.
- MD5 in the ETag. `random` in the login delay. `subprocess` with a list and `--`. `preview()` path handling.
Login timing that reveals whether an email exists, a missing rate limit and missing CSRF tokens are fair extra remarks: no points, no minus.
