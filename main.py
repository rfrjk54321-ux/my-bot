import os
import io
import random
import asyncio
from datetime import timedelta
import aiohttp
import discord
from discord import app_commands
from discord.ext import commands
from akinator.async_aki import Akinator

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


# ---------------- لعبة المارد (أكيناتور) ----------------

def question_embed(aki, question):
    embed = discord.Embed(title="🧞 المارد", description=f"**{question}**", color=BLUE)
    embed.set_footer(text=f"السؤال {aki.step + 1}")
    return embed


class GenieGame(discord.ui.View):
    def __init__(self, aki, user_id):
        super().__init__(timeout=600)
        self.aki = aki
        self.user_id = user_id

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("هذي مو لعبتك.", ephemeral=True)
            return False
        return True

    async def answer(self, interaction: discord.Interaction, ans: str):
        await interaction.response.defer()
        try:
            question = await self.aki.answer(ans)
            if self.aki.progression >= 80 or self.aki.step >= 79:
                return await self.show_guess(interaction)
            await interaction.edit_original_response(embed=question_embed(self.aki, question), view=self)
        except Exception as e:
            await interaction.followup.send(f"صار خطأ: {e}", ephemeral=True)

    async def show_guess(self, interaction: discord.Interaction):
        guess = await self.aki.win()
        embed = discord.Embed(
            title=f"🧞 أظن شخصيتك هي: {guess['name']}",
            description=guess.get("description", ""),
            color=BLUE,
        )
        if guess.get("absolute_picture_path"):
            embed.set_image(url=guess["absolute_picture_path"])
        await interaction.edit_original_response(embed=embed, view=None)
        self.stop()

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
        await interaction.response.defer()
        try:
            question = await self.aki.back()
            await interaction.edit_original_response(embed=question_embed(self.aki, question), view=self)
        except Exception:
            await interaction.followup.send("ما تقدر ترجع أكثر من كذا.", ephemeral=True)

    @discord.ui.button(label="Stop", style=discord.ButtonStyle.danger, row=2)
    async def stop_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.edit_message(content="🛑 تم إيقاف اللعبة.", embed=None, view=None)
        self.stop()


class GenieStart(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="ابدأ اللعبة", style=discord.ButtonStyle.success, emoji="🧞", custom_id="genie_start")
    async def start(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        try:
            aki = Akinator()
            question = await aki.start_game(language="ar")
        except Exception as e:
            return await interaction.followup.send(f"ما قدرت أبدأ اللعبة: {e}", ephemeral=True)

        await interaction.followup.send(
            embed=question_embed(aki, question),
            view=GenieGame(aki, interaction.user.id),
            ephemeral=True,
        )


@bot.command(name="مارد")
async def genie(ctx):
    embed = discord.Embed(
        title="🧞 المارد",
        description="فكّر في شخصية وأنا أخمّنها لك!\nاضغط **ابدأ اللعبة** وجاوب على الأسئلة، والأسئلة ما يشوفها غيرك.",
        color=BLUE,
    )
    await ctx.send(embed=embed, view=GenieStart())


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
