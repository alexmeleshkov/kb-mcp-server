# SQLAlchemy

**Category**: Library / ORM
**Website**: https://www.sqlalchemy.org
**Documentation**: https://docs.sqlalchemy.org

---

## Overview

SQLAlchemy is a Python ORM and SQL toolkit. It is explicitly NOT used in the `db-chat-nl-master` project — raw `psycopg2` and `pytds` drivers are used directly instead.

---

## db-chat-nl-master Implementation

**Not used.** The project uses raw psycopg2 and pytds drivers with manual connection pooling (`psycopg2.pool.ThreadedConnectionPool`) and parameterized queries (`%s` placeholders). This was a deliberate choice to avoid ORM abstraction overhead for a project that primarily needs read-only query access and manual pool management.

---

## Related

**Technologies often used with**: [[postgresql]], [[psycopg2]]
