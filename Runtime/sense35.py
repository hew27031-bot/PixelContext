"""Small, stateless English lexical links for candidate ranking.

An edge is evidence of related wording, never a factual assertion about an
object or the direction of a transaction. Only the static vocabulary is indexed.
"""
from __future__ import annotations

import re

from rank30 import STOP, stem


# One line is one sense. Overlap between lines does not imply transitivity.
# Underscores denote contiguous phrases, including hyphenated spellings.
_EQUIVALENTS = """
reference model exemplar template guide
specimen sample example
performer actor actress artiste player
heap stack pile mound
appear emerge surface come_out
attend watch witness
conductor conduct conducted choirmaster director
conduct lead direct
rest perch settle roost
occupation job profession trade
organise organize arrange coordinate
finance fund sponsor
recipient beneficiary
retired former ex
donate give contribute
pack wrap bundle
make compose produce
bag sack pouch
ferry carry transport
chart map plan
portray depict represent show
design draw sketch illustrate
teach tutor instruct train
store keep house
spring leap jump
measure gauge estimate
trace track survey monitor
post sign marker
nickname dubbed call
prize trophy award
monument memorial
discover uncover find unearth
celebration party festival
steep sheer vertical
corridor passage hallway
pier wharf jetty quay
door entrance doorway
route trail path walkway
group band troupe ensemble
competition contest tournament
valley vale dale glen
summit peak mountaintop
coast seashore shoreline
fabric cloth textile material
costume outfit attire
edge border rim hem
impression print imprint outline silhouette
groove indentation mark
commentator announcer broadcaster caller
young youngster junior juvenile
vessel ship boat watercraft
feed eat dine supper lunch meal dinner breakfast
purpose intend meant destined
name christen dub nickname
loft attic upper_floor
package parcel packet bundle
onstage stage on_stage
backstage wings offstage
inside within interior
open unwrap unpack unseal
matinee afternoon_show
guest visitor caller
blow breeze gust squall draught draft wind
laundry washing clothes wash
supply provide produce source
move shift stir flutter wave
bend curve curved elbow
spill tumble scatter fall_out
take_apart dismantle disassemble strip_down
fix repair mend restore
early initial first earliest
nearby adjacent neighbouring neighboring
tiny miniature little small
display show present exhibit
test try trial experiment
container receptacle vessel
opening aperture hole gap
secure fix fasten hold_down pin_down
note write_down jot_down record
path walkway trail footpath
upstairs upper_floor
downstairs ground_floor
suspend hang hung
enter entry entrance
outside exterior outer
recover retrieve get_back
return restore give_back
transform convert turn_into
carry transport convey
join fasten attach connect
mark indicate signal show
keep_out protect shield screen
roof overhead ceiling
beneath below underneath under
drop fall tumble slip
brought bring
part section portion
view viewpoint vantage_point
shade shadow silhouette
displayed exhibited shown

direct director directed
manage manager managed
coordinate coordinator coordinated
produce producer produced
founder founded cofounder
design designer designed
conduct conductor conducted
lead leader led
supervise supervisor supervised
organize organizer organized organise organiser organised
write writer wrote author penned
photograph photographer photographed
edit editor edited
illustrate illustrator illustrated
invent inventor invented
build builder built
compose composer composed
paint painter painted
curate curator curated
operate operator operated
own owner owned
engineer engineering engineered
teach teacher taught instructor
train trainer trained
support prop brace pedestal stand
stabilize steady steadying secure fasten hold_in_place
weight ballast weigh_down
pile stack heap
spiral coiled corkscrew helical
miniature model replica scale_model
midday lunch lunchtime noon
showing demonstration demonstrate demonstrate_to
repurpose reuse convert adapt
loan lend lent borrow
substitute stand_in replacement alternative

hide conceal secrete stash tuck_away hide_away keep_out_of_sight
hidden concealed unseen out_of_sight
disguise camouflage mask
concealment hiding hiding_place hideaway stash conceal
cover_up conceal hide obscure
secret covert clandestine
reveal uncover expose disclose
notice spot detect observe
discover uncover find
search seek look_for hunt_for
recover retrieve get_back reclaim
lose misplace
missing lost misplaced
forget overlook
remember recall recollect
improvise make_do make_do_with rig_up jury_rig cobble_together fashion
improvised makeshift homemade jury_rigged ad_hoc do_it_yourself diy
improvisation workaround stopgap makeshift improvised improvise jury_rig jury_rigged
repurpose reuse re_use recycle re_purpose adapt
substitute replacement stand_in alternative
substitute replace swap exchange switch
instead_of in_place_of in_lieu_of rather_than
temporary temporarily short_term provisional interim stopgap
repair fix mend restore patch_up
maintenance servicing
use employ utilize utilise put_to_use
use_as serve_as double_as act_as function_as stand_in_for
repurpose turn_into convert_into press_into_service
malfunction breakdown failure fault
malfunction fail break_down not_working quit_working stop_working give_out not_functioning
broken nonfunctional not_working faulty defective damaged out_of_order
damage harm ruin
crack fracture split
shatter smash break
break snap fracture
bend curve flex
bent crooked warped
twist turn rotate spin revolve
wind_up crank_up
shake tremble vibrate wobble
shaky loose wobbly unstable unsteady
stuck jammed wedged lodged trapped jam
jam clog block obstruct
unblock clear_out unclog
release free let_go
loosen slacken undo
tighten fasten secure
fasten attach affix secure fix_in_place
join connect link
tie bind lash strap knot
untie unfasten unhook undo
disconnect detach unplug
remove take_off take_out extract
install fit mount put_in
assemble build construct put_together
dismantle disassemble take_apart
align straighten line_up
adjust tune regulate
press push depress squeeze
pull tug yank drag
lift raise hoist pick_up
lower drop let_down
fall tumble topple
slide slip skid
slide glide
slippery slick
trip stumble
collide crash bump slam knock_into
hit knock strike bang
bounce rebound
stick adhere cling
sticky tacky adhesive
glue paste adhesive
wrap swaddle wind_around
unroll unfold spread_out
fold crease bend_over
pack stow put_away
carry transport haul lug
move shift relocate transfer
bring fetch
deliver hand_over drop_off
send mail dispatch ship
collect gather pick_up
receive accept obtain
buy purchase
sell sold_to
pay spend
payment cost expense price
rent hire lease
loan lend
share split divide
donate contribute give_away
give hand pass hand_over
steal take_without_permission
throw toss fling
catch grab seize
hold grasp grip clutch
keep retain preserve
leave_behind abandon
hang suspend dangle
place set_down put position lay
insert put_in slip_into slide_into
stuff cram pack_into
pour tip_into
spill slosh
leak seep drip
fill load refill
empty drain
soak drench saturate
wet damp moist soaked soggy
dry dry_out
clean wash wipe scrub
dirty soiled muddy filthy
stain mark discolor
smear smudge
scratch scuff scrape
dent ding
polish buff shine
rough coarse uneven
smooth even flat
sharp pointed
soft plush fluffy
hard rigid stiff
flexible pliable bendable
fragile delicate breakable
thick bulky
thin slim
tiny small little miniature
big huge large oversized
narrow tight
heavy weighty
cold chilly freezing icy
hot heated warm
warmth heat
cool chill refrigerate
heat warm reheat
burn scorch singe
freeze solidify
melt thaw
protect shield guard safeguard
prevent avoid avert keep_from stop
block obstruct bar impede
support prop prop_up brace hold_up
steady stabilize stabilise balance
anchor secure fix_down
shim wedge spacer
cover drape overlay
cover lid cap top_cover
seal plug close_off
close shut
open uncover
lock latch bolt
unlock unlatch unbolt
switch_on turn_on activate start_up
switch_off turn_off deactivate shut_down
start begin commence
stop halt cease
delay postpone put_off
cancel call_off
choose select pick
inspect check examine
measure gauge
estimate approximate
compare contrast
count tally
mark label tag
draw sketch
write jot scribble note
print hard_copy
read peruse
warn alert notify
signal indicate
speak say talk
yell shout scream
hear listen_to
see view watch
smell odor odour scent
noise sound
noisy loud
silent noiseless quiet soundless
silence hush quieten mute quiet
muffle dampen deaden mute silence suppress stifle quiet
soundproof insulate
reduce lessen decrease minimize minimise dampen cut_down
increase boost raise
dampen damp attenuate
cushion pad soften buffer absorb_shock padding cushioning damp_impact
softness soft soften
quieter quiet quieten silence
quieten hush muffle silent
noisy noise sound
noise din racket
stop prevent keep_from keep_quiet
slide sliding slip slipping
cover conceal obscure shield
tuck hide stash stow
clamp clip clasp
catch snag snagging
friction rubbing rub chafe
scrape drag scratch
woodchip splinter
waterproof keep_dry
piece bit fragment scrap
strip ribbon band
protection protect protective
mechanical mechanism machinery
movement motion move
part component piece
replacement replace substitute
fix repair solution workaround
borrow borrowing
noise_reduction soundproofing muffling
patch patch_up mend
fasten fastening attachment attach
padding cushioning buffer
absorb soak_up
shock impact jolt blow
vibrate oscillate
rattle clatter clank clink
clank clang
squeak squeal creak screech
buzz hum drone
click tick tap
thud thump bang
clang clank clink
ring chime
hiss whistle
beep bleep
alarm warning alert
surface exterior outside face_of
underside bottom base
edge rim border
corner angle
gap space_between opening
hole opening aperture
groove slot notch
layer coating lining
floor flooring
ground earth soil
pavement sidewalk
road street roadway
path trail track
stairs stairway steps staircase
porch veranda
cupboard cabinet
desk worktable
countertop worktop
mat rug
blanket quilt
pillow cushion
towel towelling
rag cloth
fabric cloth textile
cotton_wool batting
wool woolen woollen
wood wooden timber lumber
metal metallic
rubber rubberized rubberised
foam foam_rubber
cardboard paperboard
stone rocky rock
glass glassware
plastic polymer
elastic stretchy
string twine cord
rope line_of_rope
wire cable
chain chain_link
tape sticky_tape
hook hanger_hook
bag sack
box carton
bin trash_can dustbin
bottle flask
cup mug
basket hamper
pan skillet
pot saucepan
food meal
drink beverage
clothes clothing garment apparel attire
wear put_on don worn_on
shoe footwear
sneaker trainer
jacket coat
sweater jumper pullover
trousers pants slacks
cap hat
eyeglasses spectacles glasses
phone telephone mobile cellphone
flashlight torch
light_bulb bulb lightbulb
fridge refrigerator
faucet tap
toilet lavatory
trash rubbish garbage waste
car auto automobile
bicycle bike cycle
motorcycle motorbike
lorry truck
motor engine
tyre tire
brake braking
handle grip handgrip
knob dial
pedal foot_pedal
lever hand_lever
gear cog cogwheel
wheel caster castor
spring coil_spring
fixture fitting
rope cord
rope tie_down
scarf neckerchief
backpack rucksack knapsack
fabric textile cloth rag
band elastic_band rubber_band
shoe_lace shoelace lace
boot footwear
lock padlock
windowpane pane
doorway entrance entry
underneath beneath below
behind at_the_back_of
inside within interior
fold crease
crease wrinkle
route way path
stow store put_away
spill spillage
pour flow
shine glow gleam
brush scrub
record document log
borrowed on_loan
roller caster castor
wheel wheelset
fastener fastening
bolt screw_bolt
spanner wrench
pliers pincers
scissors shears
knife cutter blade
cut slice trim snip
tear rip shred
pierce puncture perforate
drill bore
sand smooth_down
grind sharpen
pry prise lever_open
sew stitch
knit crochet
light illuminate brighten
spill spill_over knock_over
fast quick rapid
slow slow_down decelerate
slide_off slip_off fall_off
slide_out slip_out fall_out
move shift displace
replace replacement exchange
shove push thrust
lean prop rest_against
rest set_down lay_down
sturdy strong durable
rotate rotation turning
quiet quietness silence silently quietly
lock secure bolt
quiet_down silence hush
wrap wrap_around
remove pull_off peel_off
shoot photograph take_a_picture
forget leave_behind misplace
lose go_missing
reclaim take_back get_back
fray wear_out worn_out
leak leakage seeping
crack cracked
break breakage broken
device apparatus gadget
fastening attachment
attachment connector
save rescue recover
shock_absorber damper
dampen dampening damping
quiet mute dampen
charge recharge
battery cell_battery
socket outlet
electricity power electrical
waterproof watertight water_resistant
insulation insulating
sleep nap
walk stroll
run jog
ride cycle
travel trip journey
arrive reach get_to
depart leave set_off
return come_back go_back
wait pause
hurry rush
accident mishap incident
accidental unintended inadvertent
accidentally unintentionally by_mistake
injury wound hurt
injure wound hurt
pain ache soreness
bruise contusion
bandage dressing

formerly previously former once_before used_to
abandoned disused derelict unused out_of_use no_longer_used
location site spot place venue setting
choose decide_on opt_for settle_on pick_out
occupy move_into take_over be_based_in
responsibility task duty job assignment
organize take_charge_of be_responsible_for take_responsibility_for
association society club group guild
district region locality area
watch view viewing
film movie motion_picture
applaud clap cheer show_appreciation showing_appreciation give_applause
applause acclaim clapping cheering ovation
audience spectator viewer onlooker crowd
smell scent aroma fragrance odor odour
tasty delicious appetizing appetising
win winner successful victorious
lose defeat defeated
wobble instability unsteady wobbly
wedge slip_under tuck_under shim
tabletop table_top surface_of_the_table

gesture motion signal flourish
greet greeting salute salutation welcome
copy imitate borrow_from take_inspiration_from model_on
reluctant unwilling hesitant hesitate hold_back hang_back balk baulk
uncertain undecided unsure doubtful
recognize recognise identify know tell_apart
reveal disclose give_away
mistake_for take_for confuse_with mix_up_with
mistake misidentify misinterpret misread
group party gathering band delegation
board get_aboard climb_aboard get_on
rain rainfall shower drizzle downpour
shelter refuge cover shelter_from take_shelter
space room area
occupant tenant resident lessee
lease tenancy rent rental
goods merchandise wares products
specialize specialise specialty speciality
exclusive exclusively solely only
former previous old earlier
"""

# Opposite perspectives share a transaction without identifying actor roles.
_CONVERSES = """
borrow lend loan
buy sell
purchase sell
give receive
send receive
rent rent_out
pay charge_for
"""

# Asymmetric: a query for a broad type can retrieve one specific example.
# No child-to-child expansion, even between very similar objects.
_TYPES = """
fish species : trout salmon herring pike perch cod haddock carp bass mackerel sardine eel shark sole skate plaice tuna ray minnow anchovy flounder
tree : oak maple beech birch pine spruce elm cedar willow ash fir cypress walnut poplar sycamore yew larch chestnut hornbeam hazel alder mulberry
plant flower : rose lily tulip violet fern poppy orchid lavender daisy sunflower heather bluebell thistle gentian primrose foxglove marigold moss iris daffodil
musical_instrument instrument : drum piano accordion guitar harp trumpet horn trombone flute violin bass clarinet fiddle cello mandolin oboe cymbal tambourine banjo
performer : singer dancer comedian musician acrobat juggler actor
cloth fabric : satin velvet suede calico corduroy muslin burlap hessian lace tweed
document : letter minutes certificate contract agreement ledger diary register receipt invoice deed
tool : hammer chisel screwdriver saw mallet brush shovel trowel clamp wrench drill
sport : golf tennis football rugby cricket baseball hockey rowing cycling basketball swimming
vehicle : motorcycle bicycle scooter lorry locomotive trolley sleigh coach carriage cart
colour color : amber crimson turquoise navy indigo scarlet ochre maroon violet gold bronze coral
bird : blackbird magpie kingfisher skylark kestrel raven pelican stork woodpecker
animal creature species : seal walrus otter badger rabbit hare pigeon elk stag donkey bear sheep cattle goat fox dolphin whale hound tiger lion penguin shark beaver geese goose dog cat mouse
vessel ship boat : steamer barge cruiser liner cutter tug dinghy yacht schooner ferry trawler canoe ship freighter frigate
building structure : cottage barn house mill hall shed shop factory warehouse tower stable chapel hut school tavern theater theatre kiln bakery inn brewery
bird : pigeon dove rook seagull owl lark falcon eagle swallow fowl duck finch gull
food meal eat : stew roast cake sandwich toast pie bread dish dumpling broth pastry soup porridge fish salad fruit cheese
weight ballast : stone gravel sand pebble rock metal lead iron coin
tool implement equipment : hammer mallet wrench spanner screwdriver drill pliers saw hacksaw file chisel clamp knife scissors shears shovel rake hoe crowbar prybar awl punch stapler scraper sandpaper tape_measure flashlight tweezers level
utensil cutlery : spoon fork knife ladle spatula tongs whisk chopstick
container receptacle : carton box bin jar bottle bag sack bucket pail basket tub canister flask jug bowl case tray tin
holder : rack hook stand bracket clip sleeve case holster
fastener fastening : screw bolt nail pin clip clamp tack rivet nut staple buckle zipper zip button hook snap strap cable_tie latch
hardware : hinge bolt screw nail bracket handle knob latch lock pulley cog spring washer rivet caster
mechanism machinery mechanical machine : pulley piston gear cog wheel crank axle lever ratchet motor engine gearbox bearing pedal sprocket flywheel hinge valve pump
moving_part : wheel axle gear hinge bearing pulley piston lever pedal roller slider spring
wheel : caster roller tire tyre
closure : zip zipper button buckle clasp latch lock flap lid
control : button switch knob dial lever pedal
support : bracket stand brace shim wedge prop strut leg
device appliance : phone laptop tablet camera radio clock timer printer kettle toaster blender mixer fan dryer microwave fridge refrigerator vacuum heater
vehicle transport : bike bicycle motorcycle motorbike car automobile van truck lorry bus tram train scooter boat aircraft taxi
furniture : chair stool sofa couch bed desk table cabinet cupboard drawer dresser shelf bench armchair bookcase
surface : tabletop table_top desktop desk table countertop counter worktop floor wall pavement sidewalk shelf bench workbench windowsill tile glass concrete asphalt
floor flooring : tile linoleum carpet floorboard hardwood
fabric cloth textile : cotton wool felt canvas silk nylon polyester denim flannel linen fleece velvet burlap satin suede muslin microfiber microfibre
material : wood timber metal steel iron aluminum aluminium copper brass rubber plastic silicone foam cork glass ceramic porcelain tile concrete stone leather cardboard paper fabric cloth cotton felt wool canvas nylon denim linen polyester silk fleece latex vinyl mesh plywood sponge
wood timber : plywood oak pine cedar hardwood balsa maple bamboo
metal metallic : steel iron aluminum aluminium copper brass bronze tin zinc lead titanium silver gold
clothes clothing garment apparel attire : sock stocking mitten footwear boot sneaker shoe shirt blouse tshirt t_shirt sweater jumper pullover sweatshirt hoodie jacket coat overcoat raincoat vest trousers pants jeans shorts skirt dress glove hat cap scarf apron belt tie sleeve collar cuff
accessory : belt scarf glove hat cap tie headband wristband necklace bracelet earring watch sunglasses
outerwear : jacket coat raincoat overcoat parka windbreaker
footwear shoe : sneaker trainer boot sandal slipper clog heel loafer
headwear : hat cap helmet hood
linen bedding : towel sheet pillow pillowcase blanket quilt duvet comforter
noise sound noisy : rattle clatter squeak squeal creak screech buzz hum drone click tick thud thump bang clang clank clink ring chime beep bleep hiss whistle whine crunch rustle scrape pop snap knock roar rumble chirp slam
vibration : shake rattle wobble tremor
liquid : water milk juice coffee tea oil paint glue
drink beverage : water milk juice coffee tea soda beer wine lemonade cider cordial cocoa punch ale lager smoothie cocktail
treat sweet snack dessert : pie cake pastry biscuit cookie shortbread tart scone bun brownie fudge chocolate pudding ice_cream doughnut donut candy sweet
site venue : mine pit quarry depot station barn mill warehouse factory yard garage hall school
club association : society circle league union guild collective
film movie : documentary cartoon newsreel comedy drama
animal creature : mammal reptile fish horse dog cat rabbit sheep cow goat pig bear fox wolf bird
bird : fowl poultry parrot gull swallow swan finch sparrow duck goose hen rooster crane heron pigeon dove hawk owl falcon eagle robin crow
dog : puppy hound terrier collie spaniel retriever poodle setter shepherd sheepdog
sheep : ewe ram lamb
horse : mare colt foal stallion pony gelding
cattle : cow bull calf ox
pig : sow piglet boar
weather : rain shower wind sunshine snow storm fog frost thunder sleet hail
space : office hall basement cellar attic studio workshop kitchen room
group : audience crowd committee congregation choir club squad team
goods : clothing furniture food tools equipment supplies produce
food : bread rice soup sandwich pasta fruit vegetable meat cheese egg cake biscuit cookie
fruit : apple pear orange banana grape peach lemon berry
lighting : lamp flashlight torch candle lantern bulb
electronics : phone laptop computer tablet radio camera television speaker monitor charger
stationery : paper pen pencil marker eraser stapler ruler paperclip notebook envelope
personal_belongings valuables : wallet purse phone keys keyring watch jewelry jewellery
room : bedroom kitchen office hallway bathroom garage cellar attic basement
storage : drawer cabinet cupboard closet shelf locker box trunk bin
damage : crack dent scratch scuff stain tear leak hole fracture
injury : cut burn bruise scrape sprain fracture blister
"""

# Directed associations are less specific than categories or synonyms.
_PURPOSES = """
weigh weigh_down anchor : ballast fill hem pocket pin heavy stone
depict outline show : pattern imprint carving groove feature engrave impression
voice commentary commentate : announce call narrate describe
echo acoustic soundproof : dampen muffle curtain cloth felt
smell scent : sniff waft fragrant aroma delicious
applaud : appreciation applause cheer clap
specialise specialize : exclusively solely dedicated focus_on
shelter : dry_off stay_dry indoors under_cover
tour : guide guided visit
occupant : lease tenant landlord
wedge : steady stabilize level slip_under
cut slice trim snip : knife scissors shears blade razor saw cutter
grip grasp hold : handle knob clamp pliers tongs vise vice
pry lever_open : crowbar prybar screwdriver
tighten loosen undo : wrench spanner pliers screwdriver bolt screw nut
fasten secure attach join : bolt screw nail pin clip clamp stapler staple strap tape glue rope string knot zip_tie cable_tie
bind tie bundle : cord string rope twine elastic ribbon band strap lace wire
adhere stick : glue adhesive tape
seal patch : tape glue putty caulk gasket plug
repair mend fix : patch toolkit toolbox spare_part
measure : ruler tape_measure scale gauge thermometer
mark write : pencil pen marker chalk crayon
pierce puncture : needle pin awl drill nail
sew stitch : needle thread
light illuminate : lamp flashlight torch candle lantern bulb
power charge : charger battery adapter outlet socket
clean scrub wipe dry : mop towel rag cloth sponge brush tissue napkin
absorb soak_up : sponge towel cloth tissue napkin
cushion padding pad cushioning soften buffer : foam sponge rubber felt cotton batting pillow blanket folded_towel bubble_wrap padding cushion
insulate insulation : foam wool felt rubber
silence quiet muffle deaden dampen mute : padding pad felt foam soundproof earplug
stop prevent avoid reduce : suppress dampen muffle block
protect guard shield : cover case helmet glove guard sleeve shield
cover wrap : blanket sheet foil towel cloth tarp
conceal hide concealment stash : pocket compartment drawer hideaway hiding_place
improvise repurpose makeshift improvisation improvised substitute workaround : use_as press_into_service convert_into function_as serve_as double_as act_as stand_in_for turn_into in_place_of instead_of make_do temporary substitute replacement adapt reuse rig_up homemade
temporary : makeshift improvised improvised_repair
steady stabilize prop support : wedge shim brace prop stand
rotate turn spin : wheel crank axle gear motor rotor
roll : wheel caster roller
close shut lock : lid latch bolt zipper lock
unlock open : key latch
hang suspend : hook hanger nail
carry transport : bag backpack basket strap handle cart
balance weigh : weight scale
signal warn : alarm bell horn whistle
noise sound : alarm bell horn buzzer speaker
pour : pitcher jug spout funnel
cook bake heat : oven stove pan pot microwave
wear : shirt pants jacket hat coat glove shoe sock scarf jeans
"""

# Inflections not covered by the regular endings. Keep ambiguous nouns
# (saw, felt, left, ground) distinct from unrelated verbs.
_IRREGULAR = """
hide hid hidden hiding
find found
lose lost
forget forgot forgotten
make made
break broke broken
give gave given
bend bent
shake shook shaken
stick stuck
spin spun
slide slid
fall fell fallen
strike struck
tear tore torn
hold held
leave left
lay laid
hang hung
build built
take took taken
bring brought
send sent
receive received
buy bought
sell sold
lend lent
pay paid
spend spent
steal stole stolen
throw threw thrown
catch caught
keep kept
get got gotten
wear wore worn
win won winning
mistake mistook mistaken
stock stocks
stocking stockings
goods goods
draw drew drawn
write wrote written
speak spoke spoken
hear heard
run ran
ride rode ridden
drive drove driven
go went gone
come came
begin began begun
choose chose chosen
know knew known
tell told
say said
freeze froze frozen
light lit
sleep slept
sew sewn
tie tied tying
die died dying
lie lying
fit fitted
knife knives
shelf shelves
foot feet
tooth teeth
child children
person people
man men
woman women
mouse mice
leaf leaves
scarf scarves
glasses eyeglasses
improvise improvised
conceal concealed
borrow borrowed borrowing
cushion cushioning
pad padding padded
slide sliding
slip slipping
fasten fastening
damage damaged
shock shocked
insulate insulating
bruise bruised
heat heated
cover covered
fold folded
rig rigged
use used
muffle muffling muffled
quiet quieted
"""


_DOUBLE = frozenset("""
stop drop trip slip grip grab rub step slap tap snap clip pin plug jam fit
wrap strap rip spin cut put set get run sit jog hit shut spot slip skid plan
pad prop stab trim tag knot rub tip drip scrub clog cram stab hum chat trip
tug drag shop knit mug slam rig rob clap skip wet dig win
""".split())


def _forms(word):
    """Predict common orthographic variants of a vocabulary lemma."""
    if word.endswith("y") and word[-2:-1] not in "aeiou":
        yield word[:-1] + "ies"
        yield word[:-1] + "ied"
        yield word + "ing"
        return
    yield word + ("es" if word.endswith(("s", "x", "z", "ch", "sh")) else "s")
    if word.endswith("e"):
        yield word + "d"
        yield word[:-1] + "ing"
    else:
        base = word + word[-1] if word in _DOUBLE else word
        yield base + "ing"
        yield base + "ed"


def _compile():
    vocabulary = set()
    edges = []
    for rows, weight, symmetric in (
        (_EQUIVALENTS, 2.35, True), (_CONVERSES, 2.15, True),
        (_TYPES, 1.8, False), (_PURPOSES, 1.15, False)
    ):
        for row in rows.strip().splitlines():
            head, _, tail = row.partition(":")
            sources = head.split()
            targets = sources if symmetric else tail.split()
            vocabulary.update(sources)
            vocabulary.update(targets)
            edges.append((sources, targets, weight))

    irregular = [row.split() for row in _IRREGULAR.strip().splitlines()]
    words = {w for term in vocabulary for w in term.split("_")}
    words.update(row[0] for row in irregular)
    roots = {w: w for w in words}
    for word in sorted(words):
        if len(word) >= 3:
            for variant in _forms(word):
                roots.setdefault(variant, word)
    for word, *variants in irregular:
        for form in variants:
            roots[form] = word
    phrases = {}
    keys = {}
    for term in sorted(vocabulary):
        parts = tuple(roots[w] for w in term.split("_"))
        if len(parts) > 1:
            phrases.setdefault(parts[0], []).append((list(parts), term))
            keys[term] = term
        else:
            keys[term] = parts[0]
    graph = {}
    for sources, targets, weight in edges:
        for source in sources:
            key = keys[source]
            scores = graph.setdefault(key, {})
            for target in targets:
                end = keys[target]
                if end != key:
                    scores[end] = max(weight, scores.get(end, 0.0))
    return roots, phrases, graph


_ROOTS, _PHRASES, _GRAPH = _compile()

# IDs containing digits and words joined by underscores are left opaque.
_WORD = re.compile(r"\b[a-z]+\b")
_NONE = (0.0, frozenset())
_CODE = re.compile(r"\b\w+(?:[-./:]\w+)+\b")
_DIGIT = re.compile(r"\d")


_SPLIT = {
    "use": (("as", "use_as"),),
    "turn": (("into", "turn_into"),),
    "convert": (("into", "convert_into"),),
    "tuck": (("away", "tuck_away"), ("under", "tuck_under")),
    "mistake": (("for", "mistake_for"),),
    "take": (("for", "take_for"),),
    "confuse": (("with", "confuse_with"),),
    "give": (("away", "give_away"),),
    "borrow": (("from", "borrow_from"),),
    "slip": (("under", "slip_under"), ("off", "slip_off"), ("out", "slip_out")),
    "keep": (("quiet", "keep_quiet"), ("from", "keep_from")),
    "prop": (("up", "prop_up"),),
}


def _read(text):
    if _DIGIT.search(text):
        text = _CODE.sub(lambda m: " " if _DIGIT.search(m[0]) else m[0], text)
    words = _WORD.findall(text.lower())
    roots = [_ROOTS.get(w, w) for w in words]
    spans = []
    for i, root in enumerate(roots):
        if root in _PHRASES:
            for pattern, phrase in _PHRASES[root]:
                if roots[i:i + len(pattern)] == pattern:
                    spans.append((phrase, i, i + len(pattern)))
        # Allow a short intervening noun phrase in "used ... as" etc.
        if root in _SPLIT:
            for tail, phrase in _SPLIT[root]:
                end = min(i + 7, len(roots))
                if tail in roots[i + 2:end]:
                    # Only the verb expresses the extra relation.
                    spans.append((phrase, i, i + 1))
    return words, roots, spans


# For polysemous examples, reject common incompatible contexts locally.
_EXCLUDE = {
    "spring": {"summer", "winter", "autumn", "season", "semester", "break"},
    "file": {"save", "upload", "download", "pdf", "folder", "document"},
    "saw": {"i", "we", "he", "she", "they", "yesterday"},
    "fan": {"team", "sport", "music", "football", "club", "concert"},
    "ring": {"finger", "wedding", "diamond", "engagement", "gold", "silver"},
    "pop": {"music", "song", "soda"},
    "case": {"trial", "court", "legal", "lawyer", "judge"},
    "boot": {"computer", "system", "disk", "startup"},
    "cap": {"price", "cost", "budget", "spend", "salary"},
    "iron": {"diet", "level", "blood", "supplement"},
    "lead": {"team", "manager", "project", "role", "engineer"},
    "charge": {"price", "fee", "pay", "dollar", "client"},
    "light": {"weight", "heavy", "carry", "luggage"},
    "trip": {"road", "journey", "travel", "flight", "vacation"},
    "table": {"data", "database", "column", "row", "spreadsheet"},
    "jam": {"bread", "fruit", "toast", "traffic"},
    "key": {"important", "point", "issue", "factor"},
    "watch": {"movie", "film", "television", "video", "tv"},
    "staple": {"food", "diet"},
    "return": {"tax", "investment"},
    "snap": {"photo", "picture", "camera"},
}


def _blocked(roots, key):
    deny = _EXCLUDE.get(key)
    if not deny:
        return False
    for i, root in enumerate(roots):
        if root == key and deny.isdisjoint(roots[max(i - 4, 0):i + 5]):
            return False
    return True


def _variant(word, literal):
    # Require the whole base, avoiding a shared-prefix or edit-distance match.
    if any(v in literal for v in _forms(word)):
        return True
    for ending in ("ies", "ied", "ing", "ed", "es", "s"):
        if word.endswith(ending):
            base = word[:-len(ending)]
            for candidate in (base, base + "e", base + "y"):
                if len(candidate) > 3 and candidate in literal and word in _forms(candidate):
                    return True
    return False


def links(query: str, passage: str) -> tuple[float, frozenset[str]]:
    """Score extra lexical evidence, returning query stems only. No text cache."""
    if not query or not passage:
        return _NONE
    return compare(_read(query), features(passage))

def features(text):
    words, roots, phrases = _read(text)
    return (set(words), roots, set(roots).union(k for k,_,_ in phrases))

def content_key(word):
    """Keep independent noun senses out of an over-broad suffix match."""
    if word in ('goods','stocking','stockings'):
        return _ROOTS[word]
    return stem(word)

def compare(query, passage, wanted=None):
    # Parsed forms belong to this request / this validated passage only.
    q, qr, qphrases = query
    literal, pr, targets = passage
    candidates = {}
    for i, (word, key) in enumerate(zip(q, qr)):
        if len(word) > 1 and word not in STOP and word not in literal:
            candidates.setdefault(key, set()).add(content_key(word) if wanted is not None else stem(word))
    for phrase, start, end in qphrases:
        extra = {stem(w) for w in q[start:end] if w not in STOP and w not in literal}
        if extra:
            candidates.setdefault(phrase, set()).update(extra)
    if not candidates:
        return _NONE
    best = {}
    for source, labels in candidates.items():
        if source in _EXCLUDE and _blocked(qr, source):
            continue
        if source in targets and not _blocked(pr, source):
            score = 2.8
        else:
            neighbors = _GRAPH.get(source)
            if neighbors:
                score = max((neighbors[t] for t in targets.intersection(neighbors)
                             if not _blocked(pr, t)), default=0.0)
            elif source not in _ROOTS and 3 < len(source) <= 48:
                score = 2.8 if _variant(source, literal) else 0.0
            else:
                continue
        if score:
            for label in labels:
                best[label] = max(score, best.get(label, 0.0))
    if wanted is not None:
        best = {k:v for k,v in best.items() if k in wanted}
    if not best:
        return _NONE
    return min(9.0, sum(best.values())), frozenset(best)

