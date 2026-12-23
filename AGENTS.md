Rules for each side are in `backend/AGENTS.md` and `client/AGENTS.md`.

# Naming

- A name makes sense at the call site, without opening the file it comes from.
- Functions start with a verb and name their object: `getLoginCodeErrorMessage`, not `errorMessage`.
- Booleans read as a yes/no question: `isLoginCodeSent`, not `codeSent`.
- One term per concept. It is "login code", not "OTP" or "email code". Plain `code` is only for locals, parameters and fields whose context is already login.
- Do not repeat what the owner says: `SessionCookie.read`, not `SessionCookie.read_session_cookie`.
- API paths, JSON fields, problem types and database names are contracts. Do not rename them for style.
