# Privacy

**Everything stays on this Mac.** InkDetect has no account, no server elsewhere, no analytics and no remote fonts. It
listens only on `127.0.0.1`, refuses requests from other sites, and runs its models with network access to model hubs
switched off.

| What | Where | How long |
|---|---|---|
| Uploaded files and page images | `var/originals/` | Deleted after 7 days by default. You can change the period, delete them earlier, or keep them until you delete them |
| Text, corrections and reports | `var/inkdetect.db` | Until you delete the assignment |
| Reference documents | `var/inkdetect.db` (text only) | Until you delete them |
| Logs | `var/*.log` | Contain no student text, names or file names |

Deletion is checked when the app starts and every few minutes while it runs. If the app is closed on the due date, the
files are removed the next time it starts.

You can also remove single pages, which deletes their image and text. Files are never kept in temporary folders after an
upload finishes.

Deleting an assignment removes its files, text, report and jobs, and removes excerpts of it from other assignments'
similarity results. The database overwrites deleted text (`secure_delete`) and its log is emptied straight away.

What InkDetect cannot control: copies in Time Machine or other backups, PDFs you export, and anyone who can sign in to
this Mac account. Turn on FileVault to protect the disk.

Schools may have rules about storing student work. InkDetect does not decide whether you may use it; check your own
school's policy.
