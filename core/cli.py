"""core.cli — GameBox Installer."""
from core.i18n import t, tf
import json
import sys
from core.games import manager_add_shared_tile, manager_backup, manager_entry, manager_export, manager_inventory, manager_move_game, manager_move_prefix, manager_orphan_trash, manager_restore, manager_sizes, manager_trash_old_copy, manager_trash_old_prefix, manager_uninstall
from core.lutris import compatibility_read, compatibility_save, register
from core.media import eject_optical
from core.runners import runner_catalog, runner_event, runner_install, runner_remove
from core.wine_tools import library_games

def run_worker():
    if len(sys.argv)==2 and sys.argv[1]=='--manage-worker':
        try:
            p=json.load(sys.stdin); action=p['action']
            if action=='inventory': result=manager_inventory()
            elif action=='restore': result=manager_restore(p['folder'],p['name'])
            elif action=='uninstall': result=manager_uninstall(p)
            elif action=='add_shared_tile': result=manager_add_shared_tile(p)
            elif action=='move_game': result=manager_move_game(p)
            elif action=='move_prefix': result=manager_move_prefix(p)
            elif action=='old_prefix_trash': result=manager_trash_old_prefix(p)
            elif action=='old_copy_trash': result=manager_trash_old_copy(p)
            elif action=='orphan_trash': result=manager_orphan_trash(p)
            else:
                e=manager_entry(p['id'])
                if action=='size': result=manager_sizes(e)
                elif action=='backup': result=manager_backup(e,p['folder'])
                elif action=='export': result=manager_export(e,p['filename'])
                else: raise ValueError(t('Nieznana operacja.'))
            print('GAMEBOX_MANAGE:'+json.dumps(result,ensure_ascii=True),flush=True)
        except Exception as ex:
            print(str(ex),file=sys.stderr,flush=True); sys.exit(1)
        sys.exit(0)

    if len(sys.argv) == 3 and sys.argv[1] == '--eject-optical':
        try:
            print(eject_optical(sys.argv[2]), flush=True)
        except Exception as e:
            print(str(e), file=sys.stderr, flush=True); sys.exit(1)
        sys.exit(0)

    if len(sys.argv) == 2 and sys.argv[1] == '--list-games':
        try:
            print('GAMEBOX_GAMES:' + json.dumps(library_games()), flush=True)
        except Exception:
            import traceback
            traceback.print_exc()
            sys.exit(1)
        sys.exit(0)

    if len(sys.argv) == 2 and sys.argv[1] == '--register':
        try:
            register(json.load(sys.stdin))
        except Exception as e:
            import traceback
            traceback.print_exc()
            sys.exit(1)
        sys.exit(0)

    if len(sys.argv) == 2 and sys.argv[1] in ('--compat-read','--compat-save'):
        try:
            payload=json.load(sys.stdin)
            if sys.argv[1]=='--compat-read': print('GAMEBOX_COMPAT:'+json.dumps(compatibility_read(payload['id'])),flush=True)
            else: compatibility_save(payload)
        except Exception:
            import traceback; traceback.print_exc(); sys.exit(1)
        sys.exit(0)

    if len(sys.argv)==5 and sys.argv[1]=='--runner-worker':
        try:
            action,kind,tag=sys.argv[2:]
            if action in ('list','install'):
                from core.worker_limits import install_worker_limits
                with install_worker_limits(30 if action=='list' else 7200):
                    if action=='list': runner_event(entries=runner_catalog(kind,tag),status=t('Lista pobrana.'),percent=100)
                    else: runner_install(kind,tag)
            elif action=='remove': runner_remove(tag)
            else: raise ValueError(t('Nieznana operacja.'))
        except Exception as e:
            runner_event(error=str(e),status=t('Operacja nieudana.'),percent=0); sys.exit(1)
        sys.exit(0)
