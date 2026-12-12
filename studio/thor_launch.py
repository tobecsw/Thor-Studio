#!/usr/bin/env python3
import os,sys
from pathlib import Path
from thor_studio import managed
def main():
    models=managed.root();spill=managed.spill()
    if models is None or spill is None:raise ValueError('Missing managed directory configuration')
    models=managed.select_models(models);spill=managed.select_spill(spill)
    engine=Path(os.environ['THOR_TELA_LAUNCHER']).resolve()
    if not engine.is_file():raise ValueError('Missing external Tela launcher')
    env=os.environ.copy()
    env.update(THOR_TELA_MODELS=str(models),THOR_TELA_SPILL=str(spill))
    os.execve(sys.executable,[sys.executable,'-B',str(engine),*sys.argv[1:]],env)
if __name__=='__main__':main()
