# Report templates

## findings.csv row
id,severity,category,title,file,lines,scenario,evidence,impact,recommendation,status
Example: F-014,CRITICAL,security,Close-all endpoint unauthenticated,backend/api/routes.py,212-230,security/no_token_configured,"auth_failopen_test.txt: 200 without token",Anyone reaching the API can flatten or halt all accounts,Fail closed when no token; require header; tests 401/200,open

## AUDIT_REPORT.md skeleton
1. Environment (machine, user, OS, Python, MT5 build, date, mode)
2. Scope and coverage table (subsystem, scenarios planned/executed/passed/failed, NOT COVERED list)
3. Findings by severity (use findings_report.py output)
4. Known-failure-pattern sweep result (24 rows: present / absent / unverifiable)
5. Evidence index (files and scripts)
6. UNKNOWN / UNVERIFIABLE list
7. Owner decisions needed (Class B) with before/after tables
8. Fix plan (ordered) and regression results (if fixes were made)
