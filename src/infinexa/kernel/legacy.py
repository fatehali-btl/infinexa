"""Names of AutoPilot Studio Next, as this product was called up to version 0.4. They are read, and never written for anything new.

This is the only file with them, apart from the formats of saved apps and extensions, which stand beside their successors. Data, keys,
automations in n8n and programs of other people still use these names, so none of them may be removed for the sake of a clean search.
"""

PRODUCT = 'AutoPilot Studio Next'
# The folder of the data, the start of the names in the vault and the entry for starting at sign-in.
STORAGE = 'AutoPilotStudioNext'
VARIABLE = 'AUTOPILOT_NEXT_HOME'
DATABASE = 'studio-next.sqlite'
# What the earlier server and background process ask for. Programs that start an app still send the second one.
PAGE_HEADER, TOKEN_HEADER = 'X-AutoPilot', 'X-AutoPilot-Token'
# Stands in every finished copy that the step for backups made.
BACKUP_MARKER = '.autopilot-backup.json'
# The names of the credentials that it made in n8n start with this.
N8N_NAME = PRODUCT
