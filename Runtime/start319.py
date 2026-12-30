"""Entry point for the independent PXB1 store; no live hook configuration changes."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import cli314
if __name__=='__main__':
    args=sys.argv[1:] or ['studio']
    if args[0]=='--version':
        import fast316
        print('PixelContext 3.19.0 · PXB1 · '+fast316.backend())
    else:
        if args[0] not in ('studio','native'):args.insert(0,'native')
        cli314.run(args)

