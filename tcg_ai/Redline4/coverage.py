"""Explicit card allowlist. Unsupported effects are never approximated."""
LEGENDS = {'adam-smasher-ender-of-legends','muamar-reyes-el-capita-n','goro-takemura-hands-unclean','hanako-arasaka-daughter-of-the-emperor','lucyna-kushinada-fresh-beginnings'}
UNITS = {'rockn-rockerboy','psycho-squad','emergency-atlus','animals-wrecker','secondhand-bombus','corpo-security','ruthless-lowlife','riding-nomad','field-operator','valentino-street-racer','maxtac-av','nadia-fighting-through-grief','maxtac-heavy','maxtac-suppression-team','swordwise-huscle','minotaur','goro-takemura-losing-his-way','sandayu-oda-hanako-s-guardian','johnny-silverhand-never-stop-fighting','dexter-deshawn-one-last-chance','delamain-rideshare-ai','jacked-in-voodoo-boy','maxtac-squadron'}
GEARS = {'mantis-blades','mandibular-upgrade','riot-shield','sandevistan','adrenaline-converter','satori-sword-of-saburo','netwatch-netdriver','zetatech-faceplate'}
PROGRAMS = {'afterparty-at-lizzie-s','industrial-assembly','peace-offering','trust-no-one','floor-it','corporate-surveillance','memory-relapse','take-control','detonate','wild-in-the-streets','bootleg-black-sapphire-show','les-e-le-mens','don-t-fear-the-reaper','chrome-reverie','nocturne-op55-n1','pyramid-song','towerfall','safety-override','reboot-optics'}
SUPPORTED = LEGENDS | UNITS | GEARS | PROGRAMS
RULES_VERSION = '2026-10-29'
ENGINE_VERSION = '1.0.0-supported-pool'
