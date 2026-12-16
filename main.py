import os
import io
import json
import random
import asyncio
from datetime import timedelta
import aiohttp
import discord
from discord import app_commands
from discord.ext import commands

intents = discord.Intents.default()
intents.members = True
intents.message_content = True

bot = commands.Bot(command_prefix="$", intents=intents)

OWNER_ID = 1335837975300542554  # ايديك انت
RED = 0xE02B2B
BLUE = 0x2E8BFF

dot_count = {}
DOT_TIMEOUT_MINUTES = 3  # مدة التايم

spam_track = {}  # {user_id: (آخر رسالة, عدد التكرار)}
SPAM_LIMIT = 4
SPAM_TIMEOUT_MINUTES = 5

dot_replies = [
    "يلبى الحلو اللي ينقط … {user}",
    "النقطه منك تكفي {user}",
    "النقطه وصلت ياحلو/ه {user}",
    "وصل وصل اللي يبي يحلي شاتكم {user}",
    "نقطه؟ وبعدين رح الله يحفضك {user}",
    "ذي نقطه ولا لفت انتباه؟ {user}",
    "يجماعه عطوه كلام حلو محتاج/ه {user}",
]


@bot.event
async def setup_hook():
    await init_db()
    bot.add_view(StickerPanel())
    bot.add_view(GenieStart())
    await bot.tree.sync()


@bot.event
async def on_ready():
    print(f"البوت شغال: {bot.user}")


@bot.event
async def on_message(message):
    if message.author.bot:
        return

    # ----- النقطة (لها نظام خاص، ما تدخل في السبام) -----
    if message.content.strip() == ".":
        uid = message.author.id
        count = dot_count.get(uid, 0) + 1
        dot_count[uid] = count

        if count <= 4:
            reply = random.choice(dot_replies).format(user=message.author.mention)
            await message.channel.send(reply)

        elif count == 5:
            await message.channel.send(f"يبوي هد لا اعطيك تايم {message.author.mention}")

        else:
            await message.channel.send(
                f"انا ماقلت لك اذا عدتها بيجيك تايم؟ يالله خذ {DOT_TIMEOUT_MINUTES} دقايق رح وتعال {message.author.mention}"
            )
            try:
                await message.author.timeout(timedelta(minutes=DOT_TIMEOUT_MINUTES), reason="نقطه")
            except discord.Forbidden:
                await message.channel.send("ما أقدر أعطيه تايم، رتبتي أقل منه أو ما عندي صلاحية.")
            dot_count[uid] = 0

        await bot.process_commands(message)
        return

    # ----- أي رسالة غير النقطة تصفّر عداد النقطة -----
    dot_count.pop(message.author.id, None)

    # ----- مضاد السبام (للرسائل العادية فقط) -----
    if message.guild and not message.author.guild_permissions.administrator:
        content = message.content.strip().lower()
        if content:
            last, count = spam_track.get(message.author.id, ("", 0))
            count = count + 1 if content == last else 1
            spam_track[message.author.id] = (content, count)

            if count >= SPAM_LIMIT:
                spam_track[message.author.id] = ("", 0)
                try:
                    await message.author.timeout(
                        timedelta(minutes=SPAM_TIMEOUT_MINUTES), reason="سبام"
                    )
                    await message.channel.send(
                        f"🚫 {message.author.mention} سبام! أخذ تايم أوت {SPAM_TIMEOUT_MINUTES} دقايق."
                    )
                except discord.Forbidden:
                    pass
                return

    # ----- رد مياو -----
    if "مياو" in message.content:
        await message.reply("احذف احذف لاحد يشوفك هههههههه")

    await bot.process_commands(message)


# ---------------- أوامر الإدارة ----------------

@bot.command(name="قفل")
@commands.has_permissions(manage_channels=True)
async def lock(ctx):
    overwrite = ctx.channel.overwrites_for(ctx.guild.default_role)
    overwrite.send_messages = False
    await ctx.channel.set_permissions(ctx.guild.default_role, overwrite=overwrite)
    await ctx.send("🔒 تم قفل الشات")


@bot.command(name="فتح")
@commands.has_permissions(manage_channels=True)
async def unlock(ctx):
    overwrite = ctx.channel.overwrites_for(ctx.guild.default_role)
    overwrite.send_messages = None
    await ctx.channel.set_permissions(ctx.guild.default_role, overwrite=overwrite)
    await ctx.send("🔓 تم فتح الشات")


@bot.command(name="حذف", aliases=["مسح"])
@commands.has_permissions(manage_messages=True)
async def clear(ctx, amount: int):
    if amount < 1 or amount > 100:
        return await ctx.send("اكتب رقم من 1 إلى 100.")
    deleted = await ctx.channel.purge(limit=amount + 1)
    msg = await ctx.send(f"🧹 تم مسح {len(deleted) - 1} رسالة")
    await asyncio.sleep(3)
    await msg.delete()


@bot.command(name="تايم")
@commands.has_permissions(moderate_members=True)
async def timeout(ctx, member: discord.Member, minutes: int, *, reason=None):
    try:
        await member.timeout(timedelta(minutes=minutes), reason=reason)
        await ctx.send(f"⏳ تم إعطاء {member.mention} تايم أوت لمدة {minutes} دقيقة")
    except discord.Forbidden:
        await ctx.send("ما أقدر، رتبتي أقل منه أو ما عندي صلاحية.")


@bot.command(name="فك_تايم")
@commands.has_permissions(moderate_members=True)
async def untimeout(ctx, member: discord.Member):
    try:
        await member.timeout(None)
        await ctx.send(f"✅ تم فك التايم أوت عن {member.mention}")
    except discord.Forbidden:
        await ctx.send("ما أقدر، رتبتي أقل منه أو ما عندي صلاحية.")


@bot.command()
@commands.has_permissions(kick_members=True)
async def kick(ctx, member: discord.Member, *, reason=None):
    await member.kick(reason=reason)
    await ctx.send(f"👢 تم طرد {member.mention}")


@bot.command()
@commands.has_permissions(ban_members=True)
async def ban(ctx, member: discord.Member, *, reason=None):
    await member.ban(reason=reason)
    await ctx.send(f"🔨 تم حظر {member.mention}")


@bot.command()
@commands.has_permissions(ban_members=True)
async def unban(ctx, user_id: int):
    try:
        user = await bot.fetch_user(user_id)
        await ctx.guild.unban(user)
        await ctx.send(f"✅ تم فك الحظر عن {user}")
    except discord.NotFound:
        await ctx.send("ما لقيت هذا الشخص في قائمة المحظورين.")


@bot.command(name="فك_الكل", aliases=["unbanall"])
@commands.has_permissions(administrator=True)
async def unban_all(ctx):
    msg = await ctx.send("⏳ جاري فك الحظر عن الكل...")
    count = 0
    async for entry in ctx.guild.bans(limit=None):
        try:
            await ctx.guild.unban(entry.user)
            count += 1
            await asyncio.sleep(0.5)
        except discord.HTTPException:
            pass
    await msg.edit(content=f"✅ تم فك الحظر عن {count} شخص")


# ---------------- لعبة المارد (تخمين + تعلّم ذاتي) ----------------

QUESTIONS = {
    "real": "هل الشخصية حقيقية (مو كرتونية أو خيالية)؟",
    "male": "هل الشخصية ذكر؟",
    "arab": "هل الشخصية عربية؟",
    "football": "هل الشخصية لها علاقة بكرة القدم؟",
    "singer": "هل الشخصية تغني؟",
    "dead": "هل الشخصية متوفاة؟",
    "cartoon": "هل الشخصية كرتونية أو أنمي؟",
    "anime": "هل الشخصية من الأنمي؟",
    "superpower": "هل لها قوى خارقة أو سحر؟",
    "animal": "هل الشخصية حيوان؟",
    "wild": "هل هو حيوان بري؟",
    "tech": "هل لها علاقة بالتقنية أو العلوم؟",
    "youtube": "هل مشهورة في يوتيوب؟",
    "movie": "هل الشخصية من فيلم أو مسلسل؟",
    "game": "هل الشخصية من لعبة فيديو؟",
    "blue": "هل يغلب عليها اللون الأزرق؟",
    "mask": "هل تلبس قناع؟",
    "barca": "هل لعب في برشلونة؟",
    "saudi": "هل لعب في الدوري السعودي؟",
    "psg": "هل لعب في باريس سان جيرمان؟",
    "ninja": "هل هو من النينجا؟",
    "pirate": "هل هو قرصان؟",
    "detective": "هل هو محقق؟",
    "tiktok": "هل هو مشهور في تيك توك؟",
    "snap": "هل هو مشهور في سناب شات؟",
    "gaming": "هل يلعب ألعاب فيديو ويصوّرها؟",
    "streamer": "هل يسوي بث مباشر (ستريمر)؟",
    "comedy": "هل محتواه كوميدي أو مضحك؟",
    "challenges": "هل محتواه تحديات أو جوائز؟",
    "dance": "هل مشهور بالرقص؟",
    "boxing": "هل له علاقة بالملاكمة؟",
    "beauty": "هل محتواه مكياج وجمال؟",
    "magic": "هل محتواه خدع وسحر بصري؟",
    "from_saudi": "هل هو سعودي؟",
    "series": "هل الشخصية من مسلسل؟",
    "kid": "هل الشخصية مناسبة للأطفال؟",
    "hero": "هل هي بطل أو من الأخيار؟",
    "villain": "هل هي شخصية شريرة؟",
    "strong": "هل تشتهر بالقوة الجسدية؟",
    "funny": "هل تضحك الناس؟",
    "rich": "هل هي معروفة بالثراء؟",
    "young": "هل هي صغيرة في السن؟",
    "hair": "هل تشتهر بشعرها (لون أو شكل مميز)؟",
    "glasses": "هل تلبس نظارة؟",
    "hat": "هل تلبس قبعة أو غطاء رأس مميز؟",
    "fly": "هل تطير؟",
    "weapon": "هل تستخدم سلاح؟",
    "magic_item": "هل معها أداة سحرية؟",
    "team": "هل هي ضمن فريق أو مجموعة؟",
    "orphan": "هل هي يتيمة أو قصتها حزينة؟",
    "red": "هل يغلب عليها اللون الأحمر؟",
    "yellow": "هل يغلب عليها اللون الأصفر؟",
    "green": "هل يغلب عليها اللون الأخضر؟",
    "sports": "هل لها علاقة بالرياضة (غير كرة القدم)؟",
    "actor": "هل هي ممثلة في أفلام أو مسلسلات؟",
    "politics": "هل لها علاقة بالسياسة أو التاريخ؟",
    "food": "هل محتواها عن الأكل والطبخ؟",
    "travel": "هل محتواها عن السفر؟",
    "family": "هل محتواها عن العائلة والفلوقات؟",
}

CHARACTERS = {
    "ميسي": {"real", "male", "football", "barca", "psg", "rich"},
    "كريستيانو رونالدو": {"real", "male", "football", "saudi", "rich", "strong"},
    "نيمار": {"real", "male", "football", "barca", "psg", "saudi", "rich", "hair"},
    "مبابي": {"real", "male", "football", "psg", "rich", "young"},
    "محمد صلاح": {"real", "male", "arab", "football"},
    "أم كلثوم": {"real", "arab", "singer", "dead", "glasses"},
    "راشد الماجد": {"real", "male", "arab", "singer", "from_saudi"},
    "مايكل جاكسون": {"real", "male", "singer", "dead", "hat", "dance"},
    "أينشتاين": {"real", "male", "dead", "tech", "hair"},
    "ابن سينا": {"real", "male", "arab", "dead", "tech"},
    "إيلون ماسك": {"real", "male", "tech", "rich"},
    "مستر بيست": {"real", "male", "youtube", "challenges", "rich"},
    "المارد (جيني)": {"male", "cartoon", "superpower", "movie", "blue", "hero", "fly", "kid", "funny", "magic_item"},
    "علاء الدين": {"male", "arab", "cartoon", "movie", "hero", "kid", "young", "magic_item"},
    "ميكي ماوس": {"male", "cartoon", "animal", "movie", "hero", "kid"},
    "توم (توم وجيري)": {"male", "cartoon", "animal", "funny", "kid"},
    "سبونج بوب": {"male", "cartoon", "funny", "kid", "yellow", "young"},
    "ناروتو": {"male", "cartoon", "anime", "superpower", "ninja", "hero", "young", "orphan", "hair", "weapon", "team"},
    "لوفي": {"male", "cartoon", "anime", "superpower", "pirate", "hero", "hat", "team", "strong", "young"},
    "غوكو": {"male", "cartoon", "anime", "superpower", "hero", "strong", "hair", "team", "fly"},
    "كونان": {"male", "cartoon", "anime", "detective", "hero", "glasses", "young", "kid", "team"},
    "سبايدرمان": {"male", "superpower", "movie", "mask", "hero", "red", "young", "team", "orphan"},
    "باتمان": {"male", "movie", "mask", "hero", "rich", "orphan", "team"},
    "هاري بوتر": {"male", "superpower", "movie", "hero", "young", "glasses", "orphan", "magic_item", "team", "kid"},
    "إلسا": {"cartoon", "superpower", "movie", "hero", "hair", "kid", "blue"},
    "سونيك": {"male", "cartoon", "animal", "game", "blue", "superpower", "hero", "kid", "team"},
    "ماريو": {"male", "cartoon", "game", "hero", "kid", "hat", "red"},
    "بيكاتشو": {"cartoon", "anime", "animal", "game", "superpower", "hero", "kid", "yellow"},
    "دورايمون": {"male", "cartoon", "anime", "animal", "blue", "hero", "kid", "funny", "fly", "magic_item"},
    "ستيتش": {"male", "cartoon", "animal", "movie", "blue", "kid", "funny"},
    "سيمبا": {"male", "cartoon", "animal", "wild", "movie", "hero", "kid", "young"},
    "بيوديباي": {"real", "male", "youtube", "gaming", "comedy", "funny", "rich"},
    "ماركيبلاير": {"real", "male", "youtube", "gaming", "funny"},
    "دريم": {"real", "male", "youtube", "gaming", "mask", "young"},
    "نينجا": {"real", "male", "youtube", "gaming", "streamer", "hair"},
    "كاي سينات": {"real", "male", "youtube", "streamer", "young"},
    "لوغان بول": {"real", "male", "youtube", "boxing", "comedy", "rich"},
    "زاك كينغ": {"real", "male", "tiktok", "magic", "comedy", "young", "funny"},
    "خابي لامي": {"real", "male", "tiktok", "comedy", "young", "funny"},
    "تشارلي داميليو": {"real", "tiktok", "dance", "young"},
    "أحمد الشقيري": {"real", "male", "arab", "from_saudi", "youtube", "travel"},
    "أبو فلة": {"real", "male", "arab", "from_saudi", "youtube", "gaming", "streamer", "funny"},
}

# ---------- التخزين (Postgres أو ملف) ----------

DATABASE_URL = os.environ.get("DATABASE_URL")
DATA_FILE = "learned.json"
db_pool = None
LEARNED = {}  # الشخصيات اللي تعلمها البوت


async def init_db():
    global db_pool
    if DATABASE_URL:
        try:
            import asyncpg
            db_pool = await asyncpg.create_pool(DATABASE_URL)
            async with db_pool.acquire() as c:
                await c.execute(
                    "CREATE TABLE IF NOT EXISTS characters "
                    "(name TEXT PRIMARY KEY, keys TEXT[] NOT NULL)"
                )
                rows = await c.fetch("SELECT name, keys FROM characters")
            for r in rows:
                LEARNED[r["name"]] = set(r["keys"])
            print(f"قاعدة البيانات شغالة، شخصيات محفوظة: {len(LEARNED)}")
        except Exception as e:
            print(f"تعذر الاتصال بقاعدة البيانات، سيتم استخدام ملف: {e}")
            db_pool = None

    if db_pool is None and os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                for n, k in json.load(f).items():
                    LEARNED[n] = set(k)
        except Exception as e:
            print(f"تعذرت قراءة الملف: {e}")

    for n, k in LEARNED.items():
        CHARACTERS.setdefault(n, set()).update(k)


async def save_character(name, keys):
    LEARNED.setdefault(name, set()).update(keys)
    CHARACTERS.setdefault(name, set()).update(keys)
    final = sorted(LEARNED[name])
    if db_pool:
        async with db_pool.acquire() as c:
            await c.execute(
                "INSERT INTO characters (name, keys) VALUES ($1, $2) "
                "ON CONFLICT (name) DO UPDATE SET keys = EXCLUDED.keys",
                name, final,
            )
    else:
        try:
            with open(DATA_FILE, "w", encoding="utf-8") as f:
                json.dump({n: sorted(k) for n, k in LEARNED.items()}, f, ensure_ascii=False)
        except Exception as e:
            print(f"تعذر الحفظ في الملف: {e}")


# ---------- منطق اللعبة ----------

ANS = {"y": 1.0, "p": 0.75, "idk": None, "pn": 0.25, "n": 0.0}
MAX_QUESTIONS = 25
MIN_BEFORE_GUESS = 12   # ما يخمّن قبل هذا العدد
EXTRA_AFTER_WRONG = 5   # أسئلة إضافية بعد تخمين غلط
MAX_WRONG = 3


class Game:
    def __init__(self, user_id):
        self.user_id = user_id
        self.history = []
        self.excluded = set()
        self.wrong = 0
        self.current = None
        self.guess = None
        self.limit = MAX_QUESTIONS


def calc_penalties(game):
    pen = {}
    for name, yes in CHARACTERS.items():
        if name in game.excluded:
            continue
        p = 0.0
        for key, a in game.history:
            val = ANS[a]
            if val is None:
                continue
            truth = 1.0 if key in yes else 0.0
            p += abs(val - truth)
        pen[name] = p
    return pen


def advance(game):
    pen = calc_penalties(game)
    if not pen or game.wrong >= MAX_WRONG:
        return "fail", None

    ranked = sorted(pen.items(), key=lambda x: x[1])
    top_name, top_pen = ranked[0]
    second_pen = ranked[1][1] if len(ranked) > 1 else top_pen + 10
    asked_count = len(game.history)

    # واثق: الأول متقدم بوضوح على الثاني
    if asked_count >= MIN_BEFORE_GUESS and second_pen - top_pen >= 3:
        return "guess", top_name

    best = top_pen
    cands = [n for n, p in pen.items() if p <= best + 1.5]
    asked = {k for k, _ in game.history}

    best_key, best_score = None, 2
    for key in QUESTIONS:
        if key in asked:
            continue
        yes_count = sum(1 for n in cands if key in CHARACTERS[n])
        if 0 < yes_count < len(cands):
            s = abs(yes_count / len(cands) - 0.5)
            if s < best_score:
                best_key, best_score = key, s

    if best_key is None or asked_count >= game.limit:
        return "guess", top_name
    return "q", best_key


def question_embed(game):
    embed = discord.Embed(
        title="🧞 المارد",
        description=f"**{QUESTIONS[game.current]}**",
        color=BLUE,
    )
    embed.set_footer(text=f"السؤال {len(game.history) + 1}")
    return embed


async def show(interaction: discord.Interaction, game, first=False):
    kind, value = advance(game)

    if kind == "q":
        game.current = value
        embed, view = question_embed(game), GenieGame(game)
    elif kind == "guess":
        game.guess = value
        embed = discord.Embed(
            title="🧞 أظن شخصيتك هي...",
            description=f"**{value}**\n\nصح ولا غلط؟",
            color=BLUE,
        )
        view = GuessView(game)
    else:
        embed = discord.Embed(
            title="🧞 غلبتني!",
            description="ما قدرت أعرف شخصيتك 😅\nعلّمني إياها وأحفظها، والمرة الجاية أعرفها!",
            color=BLUE,
        )
        view = LearnStart(game.user_id)

    if first:
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)
    else:
        await interaction.response.edit_message(embed=embed, view=view)


class OwnedView(discord.ui.View):
    def __init__(self, game, user_id):
        super().__init__(timeout=600)
        self.game = game
        self.user_id = user_id

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("هذي مو لعبتك.", ephemeral=True)
            return False
        return True


class GenieGame(OwnedView):
    def __init__(self, game):
        super().__init__(game, game.user_id)

    async def answer(self, interaction, ans):
        self.game.history.append((self.game.current, ans))
        await show(interaction, self.game)

    @discord.ui.button(label="نعم", style=discord.ButtonStyle.primary, row=0)
    async def yes(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.answer(interaction, "y")

    @discord.ui.button(label="لا", style=discord.ButtonStyle.primary, row=0)
    async def no(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.answer(interaction, "n")

    @discord.ui.button(label="انا لا اعلم", style=discord.ButtonStyle.primary, row=0)
    async def idk(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.answer(interaction, "idk")

    @discord.ui.button(label="من الممكن", style=discord.ButtonStyle.primary, row=1)
    async def probably(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.answer(interaction, "p")

    @discord.ui.button(label="الظاهر لا", style=discord.ButtonStyle.primary, row=1)
    async def probably_not(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.answer(interaction, "pn")

    @discord.ui.button(label="Back", style=discord.ButtonStyle.danger, row=2)
    async def back(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self.game.history:
            return await interaction.response.send_message("هذا أول سؤال، ما تقدر ترجع.", ephemeral=True)
        self.game.history.pop()
        await show(interaction, self.game)

    @discord.ui.button(label="Stop", style=discord.ButtonStyle.danger, row=2)
    async def stop_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.edit_message(content="🛑 تم إيقاف اللعبة.", embed=None, view=None)
        self.stop()


class GuessView(OwnedView):
    def __init__(self, game):
        super().__init__(game, game.user_id)

    @discord.ui.button(label="صح", style=discord.ButtonStyle.success, emoji="✅")
    async def correct(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = discord.Embed(
            title="🧞 عرفتها!",
            description=f"شخصيتك هي **{self.game.guess}** 😎\nتبي تعيد؟ اكتب `$مارد`",
            color=BLUE,
        )
        await interaction.response.edit_message(embed=embed, view=None)
        self.stop()

    @discord.ui.button(label="غلط", style=discord.ButtonStyle.danger, emoji="❌")
    async def wrong(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.game.excluded.add(self.game.guess)
        self.game.wrong += 1
        self.game.limit = len(self.game.history) + EXTRA_AFTER_WRONG
        await show(interaction, self.game)


# ---------- التعلّم من اللاعبين ----------

# النوع: (الاسم المعروض, الأسئلة اللي جوابها "نعم" تلقائيًا)
CATEGORIES = {
    "anime": ("أنمي", {"cartoon", "anime"}),
    "series": ("مسلسل أو فيلم", {"movie", "series"}),
    "cartoon": ("كرتون", {"cartoon", "movie"}),
    "youtube": ("يوتيوبر", {"real", "youtube"}),
    "tiktok": ("تيك توكر", {"real", "tiktok"}),
    "snap": ("سنابچاتي", {"real", "snap"}),
    "streamer": ("ستريمر / قيمر", {"real", "streamer", "gaming"}),
    "football": ("لاعب كرة", {"real", "football"}),
    "singer": ("مغني / فنان", {"real", "singer"}),
    "scientist": ("عالم / مخترع", {"real", "tech"}),
    "game": ("شخصية لعبة فيديو", {"game"}),
    "animal": ("حيوان", {"animal"}),
}

# صفات إضافية (اختيارية) - ديسكورد يسمح بـ 25 خيار كحد أقصى
TRAITS = {
    "real": "شخص حقيقي",
    "male": "ذكر",
    "arab": "عربي",
    "from_saudi": "سعودي",
    "dead": "متوفى",
    "superpower": "قوى خارقة أو سحر",
    "mask": "يلبس قناع",
    "blue": "لونه أزرق",
    "comedy": "محتواه كوميدي",
    "gaming": "يلعب ألعاب",
    "challenges": "تحديات وجوائز",
    "dance": "رقص",
    "beauty": "مكياج وجمال",
    "hero": "بطل",
    "villain": "شرير",
    "kid": "مناسب للأطفال",
    "glasses": "يلبس نظارة",
    "hat": "يلبس قبعة",
    "fly": "يطير",
    "weapon": "يستخدم سلاح",
    "red": "لونه أحمر",
    "yellow": "لونه أصفر",
    "green": "لونه أخضر",
}


class LearnModal(discord.ui.Modal, title="علّمني شخصيتك"):
    char_name = discord.ui.TextInput(label="اسم الشخصية", max_length=50)

    async def on_submit(self, interaction: discord.Interaction):
        name = " ".join(self.char_name.value.split())
        await interaction.response.send_message(
            f"تمام، الشخصية **{name}**.\nاختر نوعها، وصفاتها (اختياري)، وبعدين اضغط **حفظ**.",
            view=LearnView(name, interaction.user.id),
            ephemeral=True,
        )


class LearnStart(discord.ui.View):
    def __init__(self, user_id):
        super().__init__(timeout=600)
        self.user_id = user_id

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("هذي مو لعبتك.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="علّمني شخصيتك", style=discord.ButtonStyle.success, emoji="📚")
    async def learn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(LearnModal())


class LearnView(discord.ui.View):
    def __init__(self, name, user_id):
        super().__init__(timeout=600)
        self.name = name
        self.user_id = user_id
        self.category = None
        self.traits = []

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("هذي مو لك.", ephemeral=True)
            return False
        return True

    @discord.ui.select(
        placeholder="نوع الشخصية",
        min_values=1,
        max_values=1,
        options=[discord.SelectOption(label=v[0], value=k) for k, v in CATEGORIES.items()],
        row=0,
    )
    async def pick_category(self, interaction: discord.Interaction, select: discord.ui.Select):
        self.category = select.values[0]
        await interaction.response.defer()

    @discord.ui.select(
        placeholder="الصفات (اختياري)",
        min_values=0,
        max_values=len(TRAITS),
        options=[discord.SelectOption(label=v, value=k) for k, v in TRAITS.items()],
        row=1,
    )
    async def pick_traits(self, interaction: discord.Interaction, select: discord.ui.Select):
        self.traits = list(select.values)
        await interaction.response.defer()

    @discord.ui.button(label="حفظ", style=discord.ButtonStyle.success, emoji="💾", row=2)
    async def save(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self.category:
            return await interaction.response.send_message("اختر نوع الشخصية أول.", ephemeral=True)

        keys = set(CATEGORIES[self.category][1]) | set(self.traits)
        if "from_saudi" in keys:
            keys.add("arab")

        await save_character(self.name, keys)
        label = CATEGORIES[self.category][0]
        await interaction.response.edit_message(
            content=f"✅ تعلمت! **{self.name}** انحفظت كـ **{label}**.\nالمرة الجاية إذا أحد فكر فيها بعرفها 😎",
            view=None,
        )
        self.stop()


class GenieStart(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="ابدأ اللعبة", style=discord.ButtonStyle.success, emoji="🧞", custom_id="genie_start")
    async def start(self, interaction: discord.Interaction, button: discord.ui.Button):
        game = Game(interaction.user.id)
        await show(interaction, game, first=True)


@bot.command(name="مارد")
async def genie(ctx):
    embed = discord.Embed(
        title="🧞 المارد",
        description="فكّر في شخصية وأنا أخمّنها لك!\nاضغط **ابدأ اللعبة** وجاوب على الأسئلة، والأسئلة ما يشوفها غيرك.",
        color=BLUE,
    )
    await ctx.send(embed=embed, view=GenieStart())


@bot.command(name="شخصيات")
@commands.has_permissions(administrator=True)
async def chars_count(ctx):
    await ctx.send(f"🧞 أعرف الحين **{len(CHARACTERS)}** شخصية، منها **{len(LEARNED)}** تعلمتها من اللاعبين.")


# ---------------- نظام الستيكر ----------------

class ApproveView(discord.ui.View):
    def __init__(self, guild, name, image_bytes, requester):
        super().__init__(timeout=None)
        self.guild = guild
        self.name = name
        self.image_bytes = image_bytes
        self.requester = requester

    async def notify(self, text):
        try:
            await self.requester.send(text)
        except discord.HTTPException:
            pass

    @discord.ui.button(label="قبول", style=discord.ButtonStyle.success, emoji="✅")
    async def accept(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != OWNER_ID:
            return await interaction.response.send_message("مو لك.", ephemeral=True)
        try:
            file = discord.File(io.BytesIO(self.image_bytes), filename="sticker.png")
            await self.guild.create_sticker(
                name=self.name,
                description=f"طلب {self.requester}",
                emoji="✨",
                file=file,
            )
            await interaction.response.edit_message(content=f"✅ تمت إضافة ستيكر **{self.name}**", view=None)
            await self.notify(f"✅ تم قبول طلبك، وانضاف ستيكر **{self.name}** في السيرفر {self.guild.name}.")
        except Exception as e:
            await interaction.response.send_message(f"صار خطأ: {e}", ephemeral=True)

    @discord.ui.button(label="رفض", style=discord.ButtonStyle.danger, emoji="❌")
    async def reject(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != OWNER_ID:
            return await interaction.response.send_message("مو لك.", ephemeral=True)
        await interaction.response.edit_message(content=f"❌ تم رفض ستيكر **{self.name}**", view=None)
        await self.notify(f"❌ تم رفض طلبك لستيكر **{self.name}** في السيرفر {self.guild.name}.")


@bot.command()
async def sticker(ctx, *, name="sticker"):
    if not ctx.message.attachments:
        return await ctx.send("أرفق صورة مع الأمر. مثال: `$sticker اسم` وحط الصورة معه.")

    attachment = ctx.message.attachments[0]
    if attachment.size > 512 * 1024:
        return await ctx.send("الصورة كبيرة، لازم تكون أقل من 512KB.")

    image_bytes = await attachment.read()
    owner = await bot.fetch_user(OWNER_ID)

    view = ApproveView(ctx.guild, name, image_bytes, ctx.author)
    await owner.send(
        content=f"طلب ستيكر جديد من {ctx.author} باسم **{name}**",
        file=discord.File(io.BytesIO(image_bytes), filename="preview.png"),
        view=view,
    )
    await ctx.send("✅ تم إرسال طلبك للأونر.")


# ---------------- لوحة طلب الستيكر ----------------

class StickerNameModal(discord.ui.Modal, title="طلب ستيكر"):
    sticker_name = discord.ui.TextInput(label="اسم الستيكر", max_length=30)
    image_url = discord.ui.TextInput(
        label="رابط الصورة (اختياري)",
        placeholder="الصق الرابط هنا، أو اتركه فاضي وأرسل الصورة",
        required=False,
        max_length=500,
    )

    async def on_submit(self, interaction: discord.Interaction):
        name = self.sticker_name.value
        url = self.image_url.value.strip()
        image_bytes = None

        if url:
            await interaction.response.defer(ephemeral=True)
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.get(url) as resp:
                        if resp.status != 200:
                            return await interaction.followup.send("ما قدرت أحمّل الصورة من الرابط.", ephemeral=True)
                        image_bytes = await resp.read()
            except Exception:
                return await interaction.followup.send("الرابط غير صحيح.", ephemeral=True)

            if len(image_bytes) > 512 * 1024:
                return await interaction.followup.send("الصورة كبيرة، لازم تكون أقل من 512KB.", ephemeral=True)
        else:
            await interaction.response.send_message(
                f"✅ تمام، الاسم **{name}**.\nأرسل الحين الصورة (PNG أقل من 512KB) هنا في القناة خلال دقيقة.",
                ephemeral=True,
            )

            def check(m):
                return (
                    m.author.id == interaction.user.id
                    and m.channel.id == interaction.channel.id
                    and m.attachments
                )

            try:
                msg = await interaction.client.wait_for("message", check=check, timeout=60)
            except asyncio.TimeoutError:
                return await interaction.followup.send("انتهى الوقت، اضغط الزر وحاول مرة ثانية.", ephemeral=True)

            attachment = msg.attachments[0]
            if attachment.size > 512 * 1024:
                return await interaction.followup.send("الصورة كبيرة، لازم تكون أقل من 512KB.", ephemeral=True)

            image_bytes = await attachment.read()
            try:
                await msg.delete()
            except discord.HTTPException:
                pass

        owner = await interaction.client.fetch_user(OWNER_ID)
        view = ApproveView(interaction.guild, name, image_bytes, interaction.user)
        await owner.send(
            content=f"طلب ستيكر جديد من {interaction.user} باسم **{name}**",
            file=discord.File(io.BytesIO(image_bytes), filename="preview.png"),
            view=view,
        )
        await interaction.followup.send("✅ تم إرسال طلبك للأونر.", ephemeral=True)


class StickerPanel(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="طلب ستيكر", style=discord.ButtonStyle.primary, custom_id="sticker_request")
    async def request_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(StickerNameModal())

    @discord.ui.button(label="الشروط", style=discord.ButtonStyle.secondary, custom_id="sticker_rules")
    async def rules_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message(
            "• الصورة PNG\n• الحجم أقل من 512KB\n• يفضّل تكون مربعة (320×320)\n• لا ترسل صور مخالفة",
            ephemeral=True,
        )


sticker_group = app_commands.Group(name="sticker", description="نظام الستيكر")


@sticker_group.command(name="setup", description="إرسال لوحة طلب الستيكر")
@app_commands.checks.has_permissions(administrator=True)
async def sticker_setup(interaction: discord.Interaction):
    embed = discord.Embed(
        title="طلبات الستيكر",
        description=(
            "تبي ستيكر جديد في السيرفر؟\n\n"
            "اضغط على زر « طلب ستيكر » واكتب الاسم ثم أرسل الصورة أو الرابط حتى تصل للإدارة\n\n\n"
            "نتمنى منكم عدم إرسال أي شي غير طلبات الستيكر"
        ),
        color=RED,
    )
    await interaction.channel.send(embed=embed, view=StickerPanel())
    await interaction.response.send_message("✅ تم إرسال اللوحة.", ephemeral=True)


bot.tree.add_command(sticker_group)


bot.run(os.environ["TOKEN"])
