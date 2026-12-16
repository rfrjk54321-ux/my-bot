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

OWNER_ID = 123456789012345678  # ايديك انت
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

# الشخصيات الأساسية (ثابتة في الكود، ما تتغير). اللي يتعلمه البوت يتخزن بشكل منفصل في VOTES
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

# ---------- أسئلة إضافية ----------

QUESTIONS.update({
    "female": "هل الشخصية أنثى؟",
    "american": "هل الشخصية أمريكية؟",
    "japanese": "هل الشخصية يابانية أو من اليابان؟",
    "egyptian": "هل الشخصية مصرية؟",
    "disney": "هل الشخصية من ديزني؟",
    "superhero": "هل هي بطل خارق (سوبر هيرو)؟",
    "wizard": "هل هي ساحر أو من عالم السحرة؟",
    "cat": "هل هي من فصيلة القطط (قط، أسد...)؟",
    "mouse": "هل هي فأر؟",
    "underwater": "هل تعيش تحت الماء؟",
    "king": "هل هي ملك أو أمير أو من العائلة المالكة؟",
    "robot": "هل هي روبوت أو جاية من المستقبل؟",
    "alien": "هل هي كائن فضائي أو مخلوق غريب؟",
    "genius": "هل تشتهر بالذكاء الخارق؟",
    "doctor": "هل هي طبيب أو لها علاقة بالطب؟",
    "student": "هل هي طالب مدرسة؟",
    "fast": "هل تشتهر بالسرعة؟",
    "tail": "هل عندها ذيل؟",
    "orange": "هل يغلب عليها اللون البرتقالي؟",
    "black": "هل يغلب عليها اللون الأسود؟",
    "foodie": "هل تشتهر بحب الأكل؟",
    "minecraft": "هل مشهورة بلعبة ماينكرافت؟",
    "fortnite": "هل مشهورة بلعبة فورتنايت؟",
    "founder": "هل هي مؤسس شركة؟",
    "worldcup": "هل فاز بكأس العالم؟",
    "ballon": "هل فاز بالكرة الذهبية؟",
    "real_madrid": "هل لعب في ريال مدريد؟",
    "liverpool": "هل لعب في ليفربول؟",
    "man_united": "هل لعب في مانشستر يونايتد؟",
    "argentina": "هل هو أرجنتيني؟",
    "brazil": "هل هو برازيلي؟",
    "france": "هل هو فرنسي؟",
    "portugal": "هل هو برتغالي؟",
})

# صفات الأسئلة الجديدة للشخصيات الأساسية (اللي جوابها "نعم")
EXTRA_TRAITS = {
    "ميسي": {"worldcup", "ballon", "argentina"},
    "كريستيانو رونالدو": {"ballon", "real_madrid", "man_united", "portugal"},
    "نيمار": {"brazil"},
    "مبابي": {"worldcup", "real_madrid", "france", "fast"},
    "محمد صلاح": {"liverpool", "egyptian"},
    "أم كلثوم": {"female", "egyptian"},
    "مايكل جاكسون": {"american"},
    "أينشتاين": {"genius"},
    "ابن سينا": {"genius", "doctor"},
    "إيلون ماسك": {"american", "founder", "genius"},
    "مستر بيست": {"american"},
    "المارد (جيني)": {"disney"},
    "علاء الدين": {"disney", "king"},
    "ميكي ماوس": {"american", "disney", "mouse", "tail", "black"},
    "توم (توم وجيري)": {"american", "cat", "tail"},
    "سبونج بوب": {"american", "underwater"},
    "ناروتو": {"japanese", "orange", "foodie"},
    "لوفي": {"japanese", "foodie"},
    "غوكو": {"japanese", "orange", "foodie", "alien"},
    "كونان": {"japanese", "genius", "student"},
    "سبايدرمان": {"american", "superhero"},
    "باتمان": {"american", "superhero", "black"},
    "هاري بوتر": {"wizard", "student"},
    "إلسا": {"disney", "female", "king"},
    "سونيك": {"japanese", "tail", "fast"},
    "ماريو": {"japanese"},
    "بيكاتشو": {"japanese", "tail"},
    "دورايمون": {"japanese", "robot", "cat", "tail"},
    "ستيتش": {"disney", "alien"},
    "سيمبا": {"disney", "cat", "tail", "king"},
    "بيوديباي": {"minecraft"},
    "ماركيبلاير": {"american"},
    "دريم": {"american", "minecraft"},
    "نينجا": {"american", "fortnite"},
    "كاي سينات": {"american"},
    "لوغان بول": {"american"},
    "زاك كينغ": {"american"},
    "تشارلي داميليو": {"american", "female"},
}

for _name, _keys in EXTRA_TRAITS.items():
    CHARACTERS[_name] |= _keys

# ---------- التخزين (Postgres أو ملف) ----------
#
# نظام التعلّم الجديد: بدل ما نحفظ "الشخصية عندها هذي الصفات" فقط،
# نحفظ لكل صفة عدد الأصوات (نعم, لا) من اللاعبين.
#   - الصفة اللي ما أحد جاوب عنها تبقى "مجهولة" (ما تنحسب لا)
#   - كل لعبة تنتهي بتخمين صح تقوّي معلومات الشخصية
#   - لو لاعب غلط، أصوات اللاعبين الثانيين تصحح المعلومة مع الوقت

DATABASE_URL = os.environ.get("DATABASE_URL")
DATA_FILE = "learned.json"
db_pool = None
VOTES = {}  # {الاسم: {المفتاح: [نعم, لا]}}
AUTHORS = {}  # {الاسم: {"id": ايدي اللاعب, "name": يوزره}} أول واحد علّم الشخصية
AUTHORS_FILE = "authors.json"

BASE_WEIGHT = 4.0       # وزن معلومات الشخصيات الأساسية
TEACH_WEIGHT = 2.0      # وزن اللي يعلّمه اللاعب مباشرة
CONFIRM_WEIGHT = 0.5    # وزن اللعبة اللي انتهت بتخمين صح
MAX_VOTE_TOTAL = 40.0   # سقف الأصوات لكل صفة (عشان ما تتجمد)
UNKNOWN_PENALTY = 0.35  # عقوبة الصفة المجهولة (أخف من "لا")


def all_names():
    return set(CHARACTERS) | set(VOTES)


def find_name(name):
    """يرجّع الاسم الموجود فعلاً لو الشخصية معروفة (بدون حساسية للحروف)."""
    low = name.casefold()
    for n in all_names():
        if n.casefold() == low:
            return n
    return name


def get_p(name, key):
    """احتمال إن الجواب 'نعم' لهذي الشخصية، أو None لو ما نعرف."""
    y = n = 0.0
    base = CHARACTERS.get(name)
    if base is not None:
        if key in base:
            y += BASE_WEIGHT
        else:
            n += BASE_WEIGHT
    v = VOTES.get(name, {}).get(key)
    if v:
        y += v[0]
        n += v[1]
    if y + n == 0:
        return None
    return (y + 0.25) / (y + n + 0.5)


def answers_to_votes(answers, weight):
    """answers: {المفتاح: y/p/pn/n} -> قائمة (المفتاح, (نعم, لا))"""
    out = []
    for key, a in answers.items():
        if key not in QUESTIONS:
            continue
        if a == "y":
            out.append((key, (weight, 0.0)))
        elif a == "p":
            out.append((key, (0.6 * weight, 0.0)))
        elif a == "pn":
            out.append((key, (0.0, 0.6 * weight)))
        elif a == "n":
            out.append((key, (0.0, weight)))
    return out


def add_votes(name, items):
    d = VOTES.setdefault(name, {})
    for key, (y, n) in items:
        cur = d.setdefault(key, [0.0, 0.0])
        cur[0] += y
        cur[1] += n
        total = cur[0] + cur[1]
        if total > MAX_VOTE_TOTAL:
            f = MAX_VOTE_TOTAL / total
            cur[0] *= f
            cur[1] *= f


def write_votes_file():
    try:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(VOTES, f, ensure_ascii=False)
    except Exception as e:
        print(f"تعذر الحفظ في الملف: {e}")


def write_authors_file():
    try:
        with open(AUTHORS_FILE, "w", encoding="utf-8") as f:
            json.dump(AUTHORS, f, ensure_ascii=False)
    except Exception as e:
        print(f"تعذر حفظ ملف الأسماء: {e}")


async def persist_author(name):
    a = AUTHORS.get(name)
    if not a:
        return
    if db_pool:
        try:
            async with db_pool.acquire() as c:
                await c.execute(
                    "INSERT INTO character_authors (name, user_id, user_name) VALUES ($1, $2, $3) "
                    "ON CONFLICT (name) DO UPDATE SET user_id = EXCLUDED.user_id, user_name = EXCLUDED.user_name",
                    name, str(a["id"]), a["name"],
                )
        except Exception as e:
            print(f"تعذر حفظ اسم صاحب التعليم: {e}")
    else:
        write_authors_file()


async def persist(name):
    data = VOTES.get(name)
    if not data:
        return
    if db_pool:
        try:
            async with db_pool.acquire() as c:
                await c.execute(
                    "INSERT INTO character_votes (name, votes) VALUES ($1, $2) "
                    "ON CONFLICT (name) DO UPDATE SET votes = EXCLUDED.votes",
                    name, json.dumps(data, ensure_ascii=False),
                )
        except Exception as e:
            print(f"تعذر الحفظ في القاعدة: {e}")
    else:
        write_votes_file()


async def delete_persisted(name):
    if db_pool:
        try:
            async with db_pool.acquire() as c:
                await c.execute("DELETE FROM character_votes WHERE name = $1", name)
                await c.execute("DELETE FROM characters WHERE name = $1", name)
                await c.execute("DELETE FROM character_authors WHERE name = $1", name)
        except Exception as e:
            print(f"تعذر الحذف من القاعدة: {e}")
    else:
        write_votes_file()
        write_authors_file()


def clean_votes(raw):
    out = {}
    for k, v in raw.items():
        if k in QUESTIONS:
            out[k] = [float(v[0]), float(v[1])]
    return out


async def init_db():
    global db_pool
    migrated = []

    if DATABASE_URL:
        try:
            import asyncpg
            db_pool = await asyncpg.create_pool(DATABASE_URL)
            async with db_pool.acquire() as c:
                await c.execute(
                    "CREATE TABLE IF NOT EXISTS characters "
                    "(name TEXT PRIMARY KEY, keys TEXT[] NOT NULL)"
                )
                await c.execute(
                    "CREATE TABLE IF NOT EXISTS character_votes "
                    "(name TEXT PRIMARY KEY, votes TEXT NOT NULL)"
                )
                await c.execute(
                    "CREATE TABLE IF NOT EXISTS character_authors "
                    "(name TEXT PRIMARY KEY, user_id TEXT NOT NULL, user_name TEXT NOT NULL)"
                )
                new_rows = await c.fetch("SELECT name, votes FROM character_votes")
                old_rows = await c.fetch("SELECT name, keys FROM characters")
                author_rows = await c.fetch("SELECT name, user_id, user_name FROM character_authors")

            for r in author_rows:
                AUTHORS[r["name"]] = {"id": int(r["user_id"]), "name": r["user_name"]}

            for r in new_rows:
                try:
                    VOTES[r["name"]] = clean_votes(json.loads(r["votes"]))
                except Exception as e:
                    print(f"تعذرت قراءة {r['name']}: {e}")

            # ترحيل الشخصيات القديمة (النظام السابق)
            for r in old_rows:
                if r["name"] not in VOTES:
                    VOTES[r["name"]] = {k: [2.0, 0.0] for k in r["keys"] if k in QUESTIONS}
                    migrated.append(r["name"])

            print(f"قاعدة البيانات شغالة، شخصيات متعلمة: {len(VOTES)}")
        except Exception as e:
            print(f"تعذر الاتصال بقاعدة البيانات، سيتم استخدام ملف: {e}")
            db_pool = None

    if db_pool is None and os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                for n, v in json.load(f).items():
                    if isinstance(v, list):  # صيغة قديمة: قائمة صفات
                        VOTES[n] = {k: [2.0, 0.0] for k in v if k in QUESTIONS}
                    else:
                        VOTES[n] = clean_votes(v)
        except Exception as e:
            print(f"تعذرت قراءة الملف: {e}")

    if db_pool is None and os.path.exists(AUTHORS_FILE):
        try:
            with open(AUTHORS_FILE, "r", encoding="utf-8") as f:
                AUTHORS.update(json.load(f))
        except Exception as e:
            print(f"تعذرت قراءة ملف الأسماء: {e}")

    # حفظ المرحّلة بالنظام الجديد ثم تنظيف الجدول القديم
    for n in migrated:
        await persist(n)
    if migrated and db_pool:
        try:
            async with db_pool.acquire() as c:
                await c.execute("DELETE FROM characters WHERE name = ANY($1::text[])", migrated)
        except Exception as e:
            print(f"تعذر تنظيف الجدول القديم: {e}")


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
    for name in all_names():
        if name in game.excluded:
            continue
        p = 0.0
        for key, a in game.history:
            val = ANS[a]
            if val is None:
                continue
            prob = get_p(name, key)
            p += UNKNOWN_PENALTY if prob is None else abs(val - prob)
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
        ps = [get_p(n, key) for n in cands]
        known = [p for p in ps if p is not None]
        # لازم السؤال يفرّق بين المرشحين (في ناس نعم وناس لا)
        if not (any(p >= 0.5 for p in known) and any(p < 0.5 for p in known)):
            continue
        yes_part = sum(1 for p in known if p >= 0.5) + 0.5 * (len(ps) - len(known))
        s = abs(yes_part / len(cands) - 0.5)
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
            description="ما قدرت أعرف شخصيتك 😅\nعلّمني إياها وأحفظها، والمرة الجاية أعرفها!\n\n"
                        "ما تحتاج تعيد أجوبتك، أنا حافظها من اللعبة 😉",
            color=BLUE,
        )
        view = LearnStart(game)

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

        # تعزيز: أجوبة هذي اللعبة تقوّي معلومات الشخصية
        if len(self.game.history) >= 5:
            answers = {k: a for k, a in self.game.history}
            add_votes(self.game.guess, answers_to_votes(answers, CONFIRM_WEIGHT))
            await persist(self.game.guess)

    @discord.ui.button(label="غلط", style=discord.ButtonStyle.danger, emoji="❌")
    async def wrong(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.game.excluded.add(self.game.guess)
        self.game.wrong += 1
        self.game.limit = len(self.game.history) + EXTRA_AFTER_WRONG
        await show(interaction, self.game)


# ---------- التعلّم من اللاعبين ----------
#
# التدفق:
#   1) اللاعب يكتب اسم الشخصية
#   2) يختار نوعها (يعطينا صفات مؤكدة تلقائياً: نعم أو لا)
#   3) أجوبته من اللعبة تنحفظ تلقائياً (ما يعيدها)
#   4) البوت يسأله كم سؤال إضافي عن الصفات اللي هو أكثر شي يحتاجها
#      (الأسئلة اللي تفرّق أكثر بين الشخصيات)، وبعدين يحفظ

TEACH_QUESTIONS = 8

# النوع: (الاسم المعروض, صفات "نعم" تلقائياً, صفات "لا" تلقائياً)
_FICTION_NO = {"real", "youtube", "tiktok", "snap", "football", "singer", "streamer"}

CATEGORIES = {
    "anime": ("أنمي", {"cartoon", "anime"}, _FICTION_NO),
    "series": ("مسلسل أو فيلم", {"movie", "series"}, set()),
    "cartoon": ("كرتون", {"cartoon", "movie"}, _FICTION_NO),
    "youtube": ("يوتيوبر", {"real", "youtube"}, {"cartoon", "anime"}),
    "tiktok": ("تيك توكر", {"real", "tiktok"}, {"cartoon", "anime"}),
    "snap": ("سنابچاتي", {"real", "snap"}, {"cartoon", "anime"}),
    "streamer": ("ستريمر / قيمر", {"real", "streamer", "gaming"}, {"cartoon", "anime"}),
    "football": ("لاعب كرة", {"real", "football"}, {"cartoon", "anime"}),
    "singer": ("مغني / فنان", {"real", "singer"}, {"cartoon", "anime"}),
    "scientist": ("عالم / مخترع", {"real", "tech"}, {"cartoon", "anime"}),
    "game": ("شخصية لعبة فيديو", {"game"}, _FICTION_NO),
    "animal": ("حيوان", {"animal"}, _FICTION_NO),
    "other": ("غير ذلك", set(), set()),
}

# أسئلة ما لها معنى إلا لو صفة ثانية صحيحة (عشان ما نسأل عن برشلونة وهي شخصية كرتونية)
DEPENDS = {
    "barca": "football",
    "saudi": "football",
    "psg": "football",
    "wild": "animal",
    "worldcup": "football",
    "ballon": "football",
    "real_madrid": "football",
    "liverpool": "football",
    "man_united": "football",
    "argentina": "football",
    "brazil": "football",
    "france": "football",
    "portugal": "football",
    "mouse": "animal",
    "cat": "animal",
    "minecraft": "gaming",
    "fortnite": "gaming",
}


def pick_teach_question(known):
    """يختار السؤال اللي أكثر يفرّق بين الشخصيات المعروفة (قريب من 50/50)."""
    names = list(all_names())
    best_key, best_score = None, 2
    for key in QUESTIONS:
        if key in known:
            continue
        req = DEPENDS.get(key)
        if req and known.get(req) not in ("y", "p"):
            continue
        ps = [get_p(n, key) for n in names]
        ps = [p for p in ps if p is not None]
        if not ps:
            continue
        ratio = sum(1 for p in ps if p >= 0.5) / len(ps)
        s = abs(ratio - 0.5)
        if s < best_score:
            best_key, best_score = key, s
    return best_key


class Teach:
    def __init__(self, name, user_id, game, category):
        self.name = name
        self.user_id = user_id
        self.known = {}      # {المفتاح: y/p/pn/n}
        self.seen = set()    # الأسئلة اللي انسألت (حتى لو الجواب "ما أعلم")
        self.asked = 0
        self.current = None
        self.existed = name in all_names()

        # 1) أجوبته أثناء اللعبة
        for key, a in game.history:
            if a != "idk":
                self.known[key] = a
        # 2) صفات النوع (مؤكدة)
        _, yes_keys, no_keys = CATEGORIES[category]
        for k in yes_keys:
            self.known[k] = "y"
        for k in no_keys:
            self.known[k] = "n"
        self.seen |= set(self.known)


async def teach_show(interaction: discord.Interaction, teach):
    key = None
    if teach.asked < TEACH_QUESTIONS:
        known = {k: teach.known.get(k) for k in teach.seen}
        key = pick_teach_question(known)
    if key is None:
        return await teach_finish(interaction, teach)

    teach.current = key
    embed = discord.Embed(
        title=f"📚 علّمني {teach.name}",
        description=f"**{QUESTIONS[key]}**",
        color=BLUE,
    )
    embed.set_footer(text=f"سؤال {teach.asked + 1} من {TEACH_QUESTIONS}")
    await interaction.response.edit_message(content=None, embed=embed, view=TeachView(teach))


async def teach_finish(interaction: discord.Interaction, teach):
    # ربط منطقي: السعودي عربي
    if teach.known.get("from_saudi") in ("y", "p"):
        teach.known["arab"] = "y"

    items = answers_to_votes(teach.known, TEACH_WEIGHT)
    add_votes(teach.name, items)

    # نسجّل أول واحد علّم هذي الشخصية
    new_author = teach.name not in AUTHORS
    if new_author:
        AUTHORS[teach.name] = {"id": interaction.user.id, "name": interaction.user.name}

    verb = "حدّثت معلوماتي عن" if teach.existed else "تعلمت"
    embed = discord.Embed(
        title="🧞 تم الحفظ!",
        description=(
            f"✅ {verb} **{teach.name}** وحفظت **{len(items)}** معلومة عنها.\n"
            "المرة الجاية إذا أحد فكر فيها بعرفها 😎"
        ),
        color=BLUE,
    )
    await interaction.response.edit_message(content=None, embed=embed, view=None)

    # الحفظ بعد الرد عشان ما يتأخر على ديسكورد
    await persist(teach.name)
    if new_author:
        await persist_author(teach.name)


class TeachView(OwnedView):
    def __init__(self, teach):
        super().__init__(teach, teach.user_id)
        self.teach = teach

    async def answer(self, interaction, ans):
        t = self.teach
        t.seen.add(t.current)
        if ans != "idk":
            t.known[t.current] = ans
        t.asked += 1
        self.stop()
        await teach_show(interaction, t)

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

    @discord.ui.button(label="حفظ الآن", style=discord.ButtonStyle.success, emoji="💾", row=2)
    async def save_now(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.stop()
        await teach_finish(interaction, self.teach)


class LearnModal(discord.ui.Modal, title="علّمني شخصيتك"):
    char_name = discord.ui.TextInput(label="اسم الشخصية", max_length=50)

    def __init__(self, game):
        super().__init__()
        self.game = game

    async def on_submit(self, interaction: discord.Interaction):
        name = find_name(" ".join(self.char_name.value.split()))
        if not name:
            return await interaction.response.send_message("اكتب اسم صحيح.", ephemeral=True)
        await interaction.response.send_message(
            f"تمام، الشخصية **{name}**.\nاختر نوعها وبعدين أسألك كم سؤال سريع عنها.",
            view=LearnCategoryView(self.game, name, interaction.user.id),
            ephemeral=True,
        )


class LearnStart(discord.ui.View):
    def __init__(self, game):
        super().__init__(timeout=600)
        self.game = game
        self.user_id = game.user_id

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("هذي مو لعبتك.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="علّمني شخصيتك", style=discord.ButtonStyle.success, emoji="📚")
    async def learn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(LearnModal(self.game))


class LearnCategoryView(discord.ui.View):
    def __init__(self, game, name, user_id):
        super().__init__(timeout=600)
        self.game = game
        self.name = name
        self.user_id = user_id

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
    )
    async def pick_category(self, interaction: discord.Interaction, select: discord.ui.Select):
        teach = Teach(self.name, self.user_id, self.game, select.values[0])
        self.stop()
        await teach_show(interaction, teach)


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
    await ctx.send(
        f"🧞 أعرف الحين **{len(all_names())}** شخصية، منها **{len(VOTES)}** تعلمتها أو عدّلتها من اللاعبين."
    )


@bot.command(name="المتعلمة")
@commands.has_permissions(administrator=True)
async def learned_list(ctx):
    """يعرض الأسماء اللي علّمها اللاعبين، عشان تكتشف الأسماء الوهمية."""
    if not VOTES:
        return await ctx.send("ما تعلمت أي شخصية من اللاعبين للحين.")

    # الجديدة كلياً أول، وبعدين الأساسية اللي اتعدلت
    names = sorted(VOTES, key=lambda n: (n in CHARACTERS, n))
    lines = []
    for i, n in enumerate(names, 1):
        tag = " (أساسية، انعدلت)" if n in CHARACTERS else ""
        a = AUTHORS.get(n)
        if a:
            who = f"<@{a['id']}> ({discord.utils.escape_markdown(a['name'])})"
        else:
            who = "غير معروف"
        lines.append(f"{i}. {n}{tag} — بواسطة {who} — {len(VOTES[n])} معلومة")

    header = f"🧞 الشخصيات المتعلمة ({len(names)}):\n"
    chunk = header
    for line in lines:
        if len(chunk) + len(line) + 1 > 1900:
            await ctx.send(chunk, allowed_mentions=discord.AllowedMentions.none())
            chunk = ""
        chunk += line + "\n"
    if chunk:
        await ctx.send(chunk, allowed_mentions=discord.AllowedMentions.none())

    await ctx.send("لو لقيت اسم وهمي اكتب: `$انسى الاسم`", allowed_mentions=discord.AllowedMentions.none())


@bot.command(name="انسى")
@commands.has_permissions(administrator=True)
async def forget(ctx, *, name):
    """يمسح كل اللي تعلمه البوت عن شخصية (لو أحد خرّب معلوماتها)."""
    real = find_name(name.strip())
    if real not in VOTES:
        return await ctx.send("ما عندي معلومات متعلّمة عن هذي الشخصية.")
    VOTES.pop(real)
    AUTHORS.pop(real, None)
    await delete_persisted(real)
    if real in CHARACTERS:
        await ctx.send(f"🧹 مسحت اللي تعلمته عن **{real}** ورجعت لمعلوماتها الأساسية.")
    else:
        await ctx.send(f"🧹 نسيت **{real}** بالكامل.")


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
