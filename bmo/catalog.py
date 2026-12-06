"""Original editorial descriptions; assets stay local."""
import re

def clean_title(title):
    title=re.sub(r'\s*[\[(](?:USA|Europe|Japan|World|Rev\b|En,|En\)|v[0-9])[^\])]*[\])]','',title,flags=re.I)
    return title.replace('_',' ').replace('.nkit','').strip()

CATALOG={
 'lego star wars':('#d6c49b','#263743','', 'LEGO Star Wars','The Complete Saga','Build your way through the galaxy.','Action adventure'),
 'super mario galaxy 2':('#bad6ea','#24344a','', 'Super Mario Galaxy 2','','A new journey through the stars.','Platform adventure'),
 'super mario galaxy':('#bad6ea','#24344a','', 'Super Mario Galaxy','','Explore a galaxy of tiny worlds.','Platform adventure'),
 'sonic rivals':('#96c9f0','#17334a','', 'Sonic Rivals','','Race head-to-head through branching tracks.','Racing · PSP'),
 'sonic unleashed':('#f1c38c','#3b2c26','', 'Sonic Unleashed','','Daytime speed and nighttime adventures.','Action · Wii'),
 'littlebigplanet':('#dcbf99','#34382e','', 'LittleBigPlanet','','Explore handcrafted worlds with Sackboy.','Platformer · PSP'),
 'lego batman':('#ead283','#2d3039','', 'LEGO Batman','','Build, battle, and explore Gotham City.','Action adventure · PSP'),
 'metroid fusion':('#a9d9b2','#223830','', 'Metroid Fusion','','Explore the station and uncover the X parasite.','Action · Game Boy Advance'),
 'mega man 5':('#a9ceee','#233347','', 'Mega Man 5','','Defeat the Robot Masters and master their weapons.','Action · NES'),
 'super mario bros. 3':('#e8d79a','#39372a','', 'Super Mario Bros. 3','','Explore eight worlds of secrets and power-ups.','Platformer · NES'),
 'galaga':('#d3b7ee','#2d2941','', 'Galaga','','Dodge enemy formations and defend your fighter.','Arcade shooter · NES'),
 'super mario 64':('#d9c88a','#302d23','', 'Super Mario 64','','Explore Princess Peach’s castle and collect Power Stars.','Platformer'),
 'crash bandicoot':('#e7aa79','#422c24','', 'Crash Bandicoot','','Jump, spin, and dodge your way through the Wumpa Islands.','Platformer'),
 'kirby super star ultra':('#e9abc7','#3b2735','', 'Kirby Super Star Ultra','','A collection of adventures, copy abilities, and minigames.','Platformer'),
 'kirby':('#edabc4','#382c50','DREAM A LITTLE BIGGER','Kirby','Nightmare in Dream Land','Float, copy abilities, and bring the dreams back to Dream Land.','Platform adventure'),
 'castlevania':('#c3b4f5','#292644','AFTER DARK','Castlevania','Aria of Sorrow','Explore the castle. Collect souls. Find your way through the darkness.','Action · exploration'),
 'one piece':('#f2cf82','#203f4b','SET SAIL','One Piece','','A pocket-sized pirate adventure with Luffy and the Straw Hat crew.','Action adventure'),
 'mario kart':('#f6b5a1','#492e3c','ONE MORE RACE','Mario Kart DS','','Take the starting grid. Find a shortcut. Leave everyone in the dust.','Racing'),
 'platinum':('#c8b8fa','#332d50','YOUR NEXT ADVENTURE','Pokémon','Platinum','A new journey through Sinnoh, one discovery at a time.','Role-playing'),
 'supertux':('#a9d8f5','#213d52','A LITTLE SNOW DAY','SuperTux','','An icy world of jumps, secrets, and one determined penguin.','Platform adventure'),
}
SYSTEM_NAMES={'GBA':'GAME BOY ADVANCE','NDS':'NINTENDO DS','GB':'GAME BOY','GBC':'GAME BOY COLOR','NES':'NINTENDO','SNES':'SUPER NINTENDO','NATIVE':'DESKTOP ARCADE','MEGADRIVE':'MEGA DRIVE','PSX':'PLAYSTATION'}
SYSTEM_NAMES['N64']='NINTENDO 64'
SYSTEM_NAMES['PSP']='PLAYSTATION PORTABLE'
SYSTEM_NAMES['WII']='NINTENDO WII'
def details(title):
    value=next((v for k,v in CATALOG.items() if k in title.lower()),('#b9dfbd','#244344','',clean_title(title),'','','Your collection'))
    return dict(zip(['accent','base','kicker','name','subtitle','description','genre'],value))
