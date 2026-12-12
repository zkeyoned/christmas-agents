"""Grow the fallback song lists to 30+ per mood (12/13). Merges into the existing JSON, keeps every old entry.

    python tools/grow_library.py          # writes snaptune/fallback_songs.json and christmas_songs.json
    python tools/verify_fallback.py       # then verify against iTunes; drop whatever fails

Regular songs carry a style tag ("g") so a wish like "something jazzy" can lean the pick.
Christmas buckets may share songs across moods: there are only so many Christmas classics.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from snaptune.itunes import normalize  # noqa: E402
from snaptune.picker import CHRISTMAS_FILE, FALLBACK_FILE  # noqa: E402


def rows(text: str) -> list[dict]:
    out = []
    for line in text.strip().splitlines():
        parts = [p.strip() for p in line.split("|")]
        item = {"title": parts[0], "artist": parts[1]}
        if len(parts) > 2 and parts[2]:
            item["g"] = parts[2]
        out.append(item)
    return out


REGULAR = {
    "calm": rows("""
Holocene | Bon Iver | indie
Gymnopédie No. 1 | Erik Satie | classical
Clair de Lune | Claude Debussy | classical
Nuvole Bianche | Ludovico Einaudi | classical
Experience | Ludovico Einaudi | classical
Comptine d'un autre été, l'après-midi | Yann Tiersen | classical
Spiegel im Spiegel | Arvo Pärt | classical
Blue in Green | Miles Davis | jazz
Naima | John Coltrane | jazz
Don't Know Why | Norah Jones | jazz
Sunrise | Norah Jones | jazz
Weightless | Marconi Union | electronic
Avril 14th | Aphex Twin | electronic
Intro | The xx | electronic
Porcelain | Moby | electronic
Heartbeats | José González | acoustic
Such Great Heights | Iron & Wine | acoustic
Flightless Bird, American Mouth | Iron & Wine | acoustic
Cherry Wine | Hozier | acoustic
Mystery of Love | Sufjan Stevens | indie
Saturn | Sleeping At Last | indie
To Build a Home | The Cinematic Orchestra | indie
Re: Stacks | Bon Iver | indie
Breathe Me | Sia | pop
lovely | Billie Eilish | pop
"""),
    "nostalgic": rows("""
Landslide | Fleetwood Mac | rock
Dreams | Fleetwood Mac | rock
Vienna | Billy Joel | pop
Summer of '69 | Bryan Adams | rock
Africa | TOTO | rock
Wonderwall | Oasis | rock
1979 | The Smashing Pumpkins | rock
Time After Time | Cyndi Lauper | pop
Everybody Wants to Rule the World | Tears for Fears | pop
Don't You (Forget About Me) | Simple Minds | rock
Fast Car | Tracy Chapman | acoustic
The Boys of Summer | Don Henley | rock
Yesterday | The Beatles | rock
In My Life | The Beatles | rock
Glory Days | Bruce Springsteen | rock
Photograph | Ed Sheeran | pop
7 Years | Lukas Graham | pop
Night Changes | One Direction | pop
All Too Well | Taylor Swift | pop
Kids | MGMT | electronic
Lost in Yesterday | Tame Impala | indie
Doo Wop (That Thing) | Lauryn Hill | hiphop
Juicy | The Notorious B.I.G. | hiphop
Stand by Me | Ben E. King | soul
Ain't No Mountain High Enough | Marvin Gaye | soul
Fly Me to the Moon | Frank Sinatra | jazz
Moon River | Andy Williams | jazz
"""),
    "joyful": rows("""
Here Comes the Sun | The Beatles | rock
Walking on Sunshine | Katrina & The Waves | pop
Happy | Pharrell Williams | pop
Good as Hell | Lizzo | pop
Riptide | Vance Joy | acoustic
Brown Eyed Girl | Van Morrison | rock
Lovely Day | Bill Withers | soul
September | Earth, Wind & Fire | soul
Dancing Queen | ABBA | pop
I Wanna Dance with Somebody (Who Loves Me) | Whitney Houston | pop
Shake It Off | Taylor Swift | pop
Levitating | Dua Lipa | pop
Sunflower | Post Malone | hiphop
Good Days | SZA | rnb
Best Day of My Life | American Authors | indie
Home | Edward Sharpe & The Magnetic Zeros | indie
Ho Hey | The Lumineers | acoustic
Banana Pancakes | Jack Johnson | acoustic
Three Little Birds | Bob Marley & The Wailers | reggae
Electric Feel | MGMT | electronic
Golden | Harry Styles | pop
Watermelon Sugar | Harry Styles | pop
Kiss Me | Sixpence None the Richer | pop
Mr. Blue Sky | Electric Light Orchestra | rock
Valerie | Amy Winehouse | soul
Can't Stop the Feeling! | Justin Timberlake | pop
Island in the Sun | Weezer | rock
Vivir Mi Vida | Marc Anthony | latin
"""),
    "cozy": rows("""
Put Your Records On | Corinne Bailey Rae | soul
Sunday Morning | Maroon 5 | pop
Better Together | Jack Johnson | acoustic
Come Away with Me | Norah Jones | jazz
Lucky | Jason Mraz | acoustic
Bubbly | Colbie Caillat | acoustic
I'm Yours | Jason Mraz | acoustic
Hey There Delilah | Plain White T's | acoustic
Pink + White | Frank Ocean | rnb
Coffee | Miguel | rnb
Feeling Good | Nina Simone | jazz
La Vie en rose | Louis Armstrong | jazz
What a Wonderful World | Louis Armstrong | jazz
Dream a Little Dream of Me | Ella Fitzgerald | jazz
Cheek to Cheek | Ella Fitzgerald | jazz
The Way You Look Tonight | Frank Sinatra | jazz
Home | Michael Bublé | pop
Everything | Michael Bublé | pop
cardigan | Taylor Swift | indie
Sweater Weather | The Neighbourhood | indie
Rivers and Roads | The Head and the Heart | indie
Ophelia | The Lumineers | acoustic
Yellow | Coldplay | rock
Golden Hour | JVKE | pop
Tennessee Whiskey | Chris Stapleton | country
Wagon Wheel | Darius Rucker | country
Sunday Kind of Love | Etta James | soul
"""),
    "lonely": rows("""
Someone Like You | Adele | pop
The Night We Met | Lord Huron | indie
Skinny Love | Bon Iver | indie
Liability | Lorde | pop
drivers license | Olivia Rodrigo | pop
Hurt | Johnny Cash | country
Mad World | Gary Jules | acoustic
Everybody Hurts | R.E.M. | rock
Fix You | Coldplay | rock
The Sound of Silence | Simon & Garfunkel | acoustic
Back to December | Taylor Swift | pop
Nothing Compares 2 U | Sinéad O'Connor | pop
Creep | Radiohead | rock
Exit Music (For a Film) | Radiohead | rock
Motion Sickness | Phoebe Bridgers | indie
Say Something | A Great Big World | pop
Let Her Go | Passenger | acoustic
Lose You to Love Me | Selena Gomez | pop
when the party's over | Billie Eilish | pop
Ivy | Frank Ocean | rnb
Self Control | Frank Ocean | rnb
Marvins Room | Drake | hiphop
I Can't Make You Love Me | Bonnie Raitt | soul
Boulevard of Broken Dreams | Green Day | rock
Hallelujah | Jeff Buckley | rock
Too Good at Goodbyes | Sam Smith | pop
Stay With Me | Sam Smith | pop
"""),
    "dreamy": rows("""
Teardrop | Massive Attack | electronic
Fade Into You | Mazzy Star | rock
Video Games | Lana Del Rey | pop
Ocean Eyes | Billie Eilish | pop
Space Song | Beach House | indie
Myth | Beach House | indie
Let It Happen | Tame Impala | indie
The Less I Know the Better | Tame Impala | indie
Midnight City | M83 | electronic
Wait | M83 | electronic
Sweet Disposition | The Temper Trap | indie
Dreams | The Cranberries | rock
Heaven or Las Vegas | Cocteau Twins | indie
Lovers Rock | TV Girl | indie
Apocalypse | Cigarettes After Sex | indie
Sunsetz | Cigarettes After Sex | indie
Nights | Frank Ocean | rnb
Pink Matter | Frank Ocean | rnb
Sleepyhead | Passion Pit | electronic
Youth | Daughter | indie
Breezeblocks | alt-J | indie
Wildest Dreams | Taylor Swift | pop
Pyramid Song | Radiohead | rock
Hoppípolla | Sigur Rós | indie
Gooey | Glass Animals | indie
Electric | Alina Baraz | rnb
"""),
    "energetic": rows("""
Mr. Brightside | The Killers | rock
Don't Stop Me Now | Queen | rock
Uptown Funk | Mark Ronson | pop
Shut Up and Dance | WALK THE MOON | pop
Can't Hold Us | Macklemore & Ryan Lewis | hiphop
Lose Yourself | Eminem | hiphop
Blinding Lights | The Weeknd | pop
Titanium | David Guetta | electronic
Wake Me Up | Avicii | electronic
Levels | Avicii | electronic
The Nights | Avicii | electronic
Seven Nation Army | The White Stripes | rock
Eye of the Tiger | Survivor | rock
Thunderstruck | AC/DC | rock
Pump It | Black Eyed Peas | hiphop
HUMBLE. | Kendrick Lamar | hiphop
Stronger | Kanye West | hiphop
Hey Ya! | Outkast | hiphop
Don't Start Now | Dua Lipa | pop
Physical | Dua Lipa | pop
Dog Days Are Over | Florence + The Machine | indie
Feel It Still | Portugal. The Man | indie
Believer | Imagine Dragons | rock
Crazy in Love | Beyoncé | rnb
Toxic | Britney Spears | pop
Smells Like Teen Spirit | Nirvana | rock
Turn Down for What | DJ Snake | electronic
bad guy | Billie Eilish | pop
"""),
    "tender": rows("""
Can't Help Falling in Love | Elvis Presley | rock
Harvest Moon | Neil Young | acoustic
First Day of My Life | Bright Eyes | indie
Make You Feel My Love | Adele | pop
At Last | Etta James | soul
Thinking Out Loud | Ed Sheeran | pop
Perfect | Ed Sheeran | pop
All of Me | John Legend | pop
Lover | Taylor Swift | pop
Your Song | Elton John | pop
Just the Way You Are | Bruno Mars | pop
Turning Page | Sleeping At Last | indie
A Thousand Years | Christina Perri | pop
fallingforyou | The 1975 | indie
Something | The Beatles | rock
God Only Knows | The Beach Boys | rock
Wonderful Tonight | Eric Clapton | rock
Adore You | Harry Styles | pop
Best Part | Daniel Caesar | rnb
Get You | Daniel Caesar | rnb
Until I Found You | Stephen Sanchez | pop
Dandelions | Ruth B. | pop
Speechless | Dan + Shay | country
Die With A Smile | Lady Gaga | pop
Bloom | The Paper Kites | indie
Ho Hey | The Lumineers | acoustic
Let's Stay Together | Al Green | soul
"""),
}

XMAS = rows("""
All I Want for Christmas Is You | Mariah Carey
Last Christmas | Wham!
Rockin' Around the Christmas Tree | Brenda Lee
Jingle Bell Rock | Bobby Helms
A Holly Jolly Christmas | Burl Ives
Feliz Navidad | José Feliciano
It's the Most Wonderful Time of the Year | Andy Williams
Sleigh Ride | The Ronettes
Santa Claus Is Coming to Town | The Jackson 5
Rudolph the Red-Nosed Reindeer | Gene Autry
Here Comes Santa Claus | Gene Autry
Little Saint Nick | The Beach Boys
Wonderful Christmastime | Paul McCartney
Underneath the Tree | Kelly Clarkson
Santa Tell Me | Ariana Grande
Christmas Tree Farm | Taylor Swift
You Make It Feel Like Christmas | Gwen Stefani
Ribbons and Bows | Kacey Musgraves
Holly Jolly Christmas | Michael Bublé
Mele Kalikimaka | Bing Crosby
Merry Xmas Everybody | Slade
Step Into Christmas | Elton John
I Wish It Could Be Christmas Everyday | Wizzard
Merry Christmas Everyone | Shakin' Stevens
Snowman | Sia
Candy Cane Lane | Sia
Christmas Wrapping | The Waitresses
Linus and Lucy | Vince Guaraldi Trio
Cozy Little Christmas | Katy Perry
Run Rudolph Run | Chuck Berry
Christmas in Hollis | Run-DMC
Wizards in Winter | Trans-Siberian Orchestra
Christmas Eve / Sarajevo 12/24 | Trans-Siberian Orchestra
Santa's Coming for Us | Sia
Jingle Bell Rock | Daryl Hall & John Oates
Merry Christmas (I Don't Want to Fight Tonight) | Ramones
Santa Claus Is Back in Town | Elvis Presley
Christmas (Baby Please Come Home) | Darlene Love
8 Days of Christmas | Destiny's Child
Mistletoe | Justin Bieber
Santa Claus Is Comin' to Town | Bruce Springsteen
Must Be Santa | Bob Dylan
My Only Wish (This Year) | Britney Spears
Merry Christmas, Happy Holidays | *NSYNC
Carol of the Bells | Pentatonix
The Christmas Song | Nat King Cole
Let It Snow! Let It Snow! Let It Snow! | Dean Martin
Let It Snow! Let It Snow! Let It Snow! | Michael Bublé
Baby, It's Cold Outside | Dean Martin
Winter Wonderland | Michael Bublé
It's Beginning to Look a Lot Like Christmas | Michael Bublé
Silver Bells | Bing Crosby
(There's No Place Like) Home for the Holidays | Perry Como
Christmas Time Is Here | Vince Guaraldi Trio
O Tannenbaum | Vince Guaraldi Trio
Skating | Vince Guaraldi Trio
Merry Christmas Darling | Carpenters
This Christmas | Donny Hathaway
The Christmas Waltz | Frank Sinatra
Mistletoe and Holly | Frank Sinatra
Cold December Night | Michael Bublé
Have Yourself a Merry Little Christmas | Frank Sinatra
Have Yourself a Merry Little Christmas | Judy Garland
Glittery | Kacey Musgraves
Love Is Christmas | Sara Bareilles
Winter Things | Ariana Grande
Driving Home for Christmas | Chris Rea
Pretty Paper | Roy Orbison
I'll Be Home for Christmas | Bing Crosby
White Christmas | Bing Crosby
Merry Christmas Baby | Charles Brown
Hard Candy Christmas | Dolly Parton
Somewhere in My Memory | John Williams
Happy Xmas (War Is Over) | John Lennon
Do They Know It's Christmas? | Band Aid
Thank God It's Christmas | Queen
Fairytale of New York | The Pogues
December Song (I Dreamed of Christmas) | George Michael
Peace On Earth / Little Drummer Boy | Bing Crosby
Someday at Christmas | Stevie Wonder
What Christmas Means to Me | Stevie Wonder
Where Are You Christmas? | Faith Hill
Grown-Up Christmas List | Amy Grant
Santa Baby | Eartha Kitt
Blue Christmas | Elvis Presley
River | Joni Mitchell
Please Come Home for Christmas | Eagles
Lonely This Christmas | Mud
Christmases When You Were Mine | Taylor Swift
Same Old Lang Syne | Dan Fogelberg
2000 Miles | The Pretenders
Miss You Most (At Christmas Time) | Mariah Carey
Christmas Makes Me Cry | Kacey Musgraves
Christmas Lights | Coldplay
Snow in California | Ariana Grande
Grown-Up Christmas List | Kelly Clarkson
Make It to Christmas | Alessia Cara
Dance of the Sugar Plum Fairy | Pyotr Ilyich Tchaikovsky
Waltz of the Flowers | Pyotr Ilyich Tchaikovsky
Believe | Josh Groban
White Winter Hymnal | Pentatonix
Hallelujah | Pentatonix
Mary, Did You Know? | Pentatonix
Little Drummer Boy | Pentatonix
God Rest Ye Merry Gentlemen | Pentatonix
O Holy Night | Josh Groban
Wrapped in Red | Kelly Clarkson
When Christmas Comes to Town | Matthew Hall
""")
X = {normalize(f"{s['title']} {s['artist']}"): s for s in XMAS}


def pick(*titles_artists: str) -> list[dict]:
    out = []
    for ta in titles_artists:
        title, artist = [p.strip() for p in ta.split("|")]
        key = normalize(f"{title} {artist}")
        assert key in X, ta
        out.append(X[key])
    return out


CHRISTMAS = {
    "joyful": pick(*"""All I Want for Christmas Is You | Mariah Carey;Last Christmas | Wham!;Rockin' Around the Christmas Tree | Brenda Lee;Jingle Bell Rock | Bobby Helms;A Holly Jolly Christmas | Burl Ives;Feliz Navidad | José Feliciano;It's the Most Wonderful Time of the Year | Andy Williams;Sleigh Ride | The Ronettes;Santa Claus Is Coming to Town | The Jackson 5;Rudolph the Red-Nosed Reindeer | Gene Autry;Here Comes Santa Claus | Gene Autry;Little Saint Nick | The Beach Boys;Wonderful Christmastime | Paul McCartney;Underneath the Tree | Kelly Clarkson;Santa Tell Me | Ariana Grande;Christmas Tree Farm | Taylor Swift;You Make It Feel Like Christmas | Gwen Stefani;Ribbons and Bows | Kacey Musgraves;Holly Jolly Christmas | Michael Bublé;Mele Kalikimaka | Bing Crosby;Merry Xmas Everybody | Slade;Step Into Christmas | Elton John;I Wish It Could Be Christmas Everyday | Wizzard;Merry Christmas Everyone | Shakin' Stevens;Snowman | Sia;Candy Cane Lane | Sia;Christmas Wrapping | The Waitresses;Linus and Lucy | Vince Guaraldi Trio;Cozy Little Christmas | Katy Perry;Santa Baby | Eartha Kitt""".split(";")),
    "energetic": pick(*"""Run Rudolph Run | Chuck Berry;Christmas in Hollis | Run-DMC;Wizards in Winter | Trans-Siberian Orchestra;Christmas Eve / Sarajevo 12/24 | Trans-Siberian Orchestra;Santa's Coming for Us | Sia;Jingle Bell Rock | Daryl Hall & John Oates;Merry Christmas (I Don't Want to Fight Tonight) | Ramones;Santa Claus Is Back in Town | Elvis Presley;Christmas (Baby Please Come Home) | Darlene Love;8 Days of Christmas | Destiny's Child;Mistletoe | Justin Bieber;Santa Claus Is Comin' to Town | Bruce Springsteen;Must Be Santa | Bob Dylan;My Only Wish (This Year) | Britney Spears;Merry Christmas, Happy Holidays | *NSYNC;Carol of the Bells | Pentatonix;All I Want for Christmas Is You | Mariah Carey;Rockin' Around the Christmas Tree | Brenda Lee;Santa Tell Me | Ariana Grande;Feliz Navidad | José Feliciano;Little Saint Nick | The Beach Boys;Step Into Christmas | Elton John;Merry Xmas Everybody | Slade;I Wish It Could Be Christmas Everyday | Wizzard;Christmas Wrapping | The Waitresses;Holly Jolly Christmas | Michael Bublé;It's the Most Wonderful Time of the Year | Andy Williams;Sleigh Ride | The Ronettes;Candy Cane Lane | Sia;Underneath the Tree | Kelly Clarkson""".split(";")),
    "cozy": pick(*"""The Christmas Song | Nat King Cole;Let It Snow! Let It Snow! Let It Snow! | Dean Martin;Let It Snow! Let It Snow! Let It Snow! | Michael Bublé;Baby, It's Cold Outside | Dean Martin;Winter Wonderland | Michael Bublé;It's Beginning to Look a Lot Like Christmas | Michael Bublé;Silver Bells | Bing Crosby;(There's No Place Like) Home for the Holidays | Perry Como;Christmas Time Is Here | Vince Guaraldi Trio;O Tannenbaum | Vince Guaraldi Trio;Skating | Vince Guaraldi Trio;Merry Christmas Darling | Carpenters;This Christmas | Donny Hathaway;The Christmas Waltz | Frank Sinatra;Mistletoe and Holly | Frank Sinatra;Cold December Night | Michael Bublé;Have Yourself a Merry Little Christmas | Frank Sinatra;Glittery | Kacey Musgraves;Love Is Christmas | Sara Bareilles;Winter Things | Ariana Grande;Cozy Little Christmas | Katy Perry;Driving Home for Christmas | Chris Rea;Pretty Paper | Roy Orbison;I'll Be Home for Christmas | Bing Crosby;White Christmas | Bing Crosby;Merry Christmas Baby | Charles Brown;Hard Candy Christmas | Dolly Parton;Linus and Lucy | Vince Guaraldi Trio;Holly Jolly Christmas | Michael Bublé;Wonderful Christmastime | Paul McCartney""".split(";")),
    "nostalgic": pick(*"""White Christmas | Bing Crosby;Have Yourself a Merry Little Christmas | Judy Garland;I'll Be Home for Christmas | Bing Crosby;Somewhere in My Memory | John Williams;Christmas Time Is Here | Vince Guaraldi Trio;Silver Bells | Bing Crosby;(There's No Place Like) Home for the Holidays | Perry Como;Happy Xmas (War Is Over) | John Lennon;Driving Home for Christmas | Chris Rea;Do They Know It's Christmas? | Band Aid;Thank God It's Christmas | Queen;Fairytale of New York | The Pogues;December Song (I Dreamed of Christmas) | George Michael;Last Christmas | Wham!;Wonderful Christmastime | Paul McCartney;Peace On Earth / Little Drummer Boy | Bing Crosby;The Christmas Song | Nat King Cole;Christmas (Baby Please Come Home) | Darlene Love;Little Saint Nick | The Beach Boys;Someday at Christmas | Stevie Wonder;What Christmas Means to Me | Stevie Wonder;Mele Kalikimaka | Bing Crosby;Merry Christmas Darling | Carpenters;Where Are You Christmas? | Faith Hill;Grown-Up Christmas List | Amy Grant;Step Into Christmas | Elton John;Rudolph the Red-Nosed Reindeer | Gene Autry;Santa Baby | Eartha Kitt;Pretty Paper | Roy Orbison;Blue Christmas | Elvis Presley""".split(";")),
    "lonely": pick(*"""Blue Christmas | Elvis Presley;River | Joni Mitchell;Please Come Home for Christmas | Eagles;Lonely This Christmas | Mud;Christmases When You Were Mine | Taylor Swift;Same Old Lang Syne | Dan Fogelberg;2000 Miles | The Pretenders;Miss You Most (At Christmas Time) | Mariah Carey;Christmas Makes Me Cry | Kacey Musgraves;Christmas Lights | Coldplay;Snow in California | Ariana Grande;Grown-Up Christmas List | Kelly Clarkson;Make It to Christmas | Alessia Cara;Where Are You Christmas? | Faith Hill;Thank God It's Christmas | Queen;Fairytale of New York | The Pogues;Christmas Time Is Here | Vince Guaraldi Trio;Merry Christmas Baby | Charles Brown;Hard Candy Christmas | Dolly Parton;Pretty Paper | Roy Orbison;Someday at Christmas | Stevie Wonder;Happy Xmas (War Is Over) | John Lennon;Do They Know It's Christmas? | Band Aid;December Song (I Dreamed of Christmas) | George Michael;I'll Be Home for Christmas | Bing Crosby;Have Yourself a Merry Little Christmas | Judy Garland;Last Christmas | Wham!;Somewhere in My Memory | John Williams;Christmas (Baby Please Come Home) | Darlene Love;Hallelujah | Pentatonix""".split(";")),
    "dreamy": pick(*"""Dance of the Sugar Plum Fairy | Pyotr Ilyich Tchaikovsky;Waltz of the Flowers | Pyotr Ilyich Tchaikovsky;Believe | Josh Groban;Somewhere in My Memory | John Williams;White Winter Hymnal | Pentatonix;Carol of the Bells | Pentatonix;Christmas Eve / Sarajevo 12/24 | Trans-Siberian Orchestra;Snowman | Sia;Snow in California | Ariana Grande;Christmas Time Is Here | Vince Guaraldi Trio;Skating | Vince Guaraldi Trio;River | Joni Mitchell;Hallelujah | Pentatonix;O Holy Night | Josh Groban;Wizards in Winter | Trans-Siberian Orchestra;Christmas Lights | Coldplay;Where Are You Christmas? | Faith Hill;Christmas Tree Farm | Taylor Swift;Glittery | Kacey Musgraves;Love Is Christmas | Sara Bareilles;Winter Things | Ariana Grande;Mary, Did You Know? | Pentatonix;Little Drummer Boy | Pentatonix;Peace On Earth / Little Drummer Boy | Bing Crosby;Happy Xmas (War Is Over) | John Lennon;When Christmas Comes to Town | Matthew Hall;O Tannenbaum | Vince Guaraldi Trio;White Christmas | Bing Crosby;God Rest Ye Merry Gentlemen | Pentatonix;Silver Bells | Bing Crosby""".split(";")),
    "calm": pick(*"""O Holy Night | Josh Groban;Hallelujah | Pentatonix;Mary, Did You Know? | Pentatonix;Christmas Time Is Here | Vince Guaraldi Trio;O Tannenbaum | Vince Guaraldi Trio;Skating | Vince Guaraldi Trio;The Christmas Song | Nat King Cole;Have Yourself a Merry Little Christmas | Frank Sinatra;White Christmas | Bing Crosby;Believe | Josh Groban;River | Joni Mitchell;Dance of the Sugar Plum Fairy | Pyotr Ilyich Tchaikovsky;Little Drummer Boy | Pentatonix;God Rest Ye Merry Gentlemen | Pentatonix;White Winter Hymnal | Pentatonix;Silver Bells | Bing Crosby;I'll Be Home for Christmas | Bing Crosby;Merry Christmas Darling | Carpenters;Pretty Paper | Roy Orbison;Somewhere in My Memory | John Williams;Waltz of the Flowers | Pyotr Ilyich Tchaikovsky;Love Is Christmas | Sara Bareilles;Glittery | Kacey Musgraves;Where Are You Christmas? | Faith Hill;Peace On Earth / Little Drummer Boy | Bing Crosby;Christmas Lights | Coldplay;Snow in California | Ariana Grande;Cold December Night | Michael Bublé;The Christmas Waltz | Frank Sinatra;When Christmas Comes to Town | Matthew Hall""".split(";")),
    "tender": pick(*"""Merry Christmas Darling | Carpenters;Love Is Christmas | Sara Bareilles;Glittery | Kacey Musgraves;Wrapped in Red | Kelly Clarkson;Christmas Tree Farm | Taylor Swift;Underneath the Tree | Kelly Clarkson;All I Want for Christmas Is You | Mariah Carey;Have Yourself a Merry Little Christmas | Frank Sinatra;Baby, It's Cold Outside | Dean Martin;The Christmas Song | Nat King Cole;When Christmas Comes to Town | Matthew Hall;Mistletoe | Justin Bieber;Santa Baby | Eartha Kitt;Christmas (Baby Please Come Home) | Darlene Love;I'll Be Home for Christmas | Bing Crosby;Make It to Christmas | Alessia Cara;Winter Things | Ariana Grande;Mary, Did You Know? | Pentatonix;Someday at Christmas | Stevie Wonder;What Christmas Means to Me | Stevie Wonder;This Christmas | Donny Hathaway;Merry Christmas Baby | Charles Brown;Grown-Up Christmas List | Amy Grant;Last Christmas | Wham!;Wonderful Christmastime | Paul McCartney;Snowman | Sia;Cozy Little Christmas | Katy Perry;Christmas Lights | Coldplay;Mistletoe and Holly | Frank Sinatra;Silver Bells | Bing Crosby""".split(";")),
}


def merge(path: Path, extra: dict) -> dict:
    data = json.loads(path.read_text("utf-8"))
    for mood, songs in extra.items():
        bucket = data.setdefault(mood, {})
        en = bucket.setdefault("en", [])
        seen = {normalize(f"{s['title']} {s['artist']}") for s in en}
        for s in songs:
            key = normalize(f"{s['title']} {s['artist']}")
            if key not in seen:
                en.append(dict(s))
                seen.add(key)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", "utf-8")
    return data


if __name__ == "__main__":
    for path, extra in ((FALLBACK_FILE, REGULAR), (CHRISTMAS_FILE, CHRISTMAS)):
        data = merge(path, extra)
        print(path.name, {m: len(b.get("en") or []) for m, b in data.items()})
