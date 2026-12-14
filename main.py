import os
from datetime import timedelta
import discord
from discord.ext import commands

intents = discord.Intents.default()
intents.members = True
intents.message_content = True

bot = commands.Bot(command_prefix="$", intents=intents)

dot_count = {}

@bot.event
async def on_ready():
    print(f"البوت شغال: {bot.user}")

@bot.event
async def on_message(message):
    if message.author.bot:
        return

    if message.content.strip() == ".":
        uid = message.author.id
        step = dot_count.get(uid, 0)

        if step == 0:
            await message.channel.send(f"نقطه من شخص عسل {message.author.mention}")
            dot_count[uid] = 1

        elif step == 1:
            await message.channel.send(f"ياجعل هاطلة ماتغيب {message.author.mention}")
            dot_count[uid] = 2

        elif step == 2:
            await message.channel.send(f"يبوي هد لا اعطيك تايم {message.author.mention}")
            dot_count[uid] = 3

        else:
            await message.channel.send(
                f"انا مو قلت لك اذا كتبت نقطه بيجيك تايم؟ يالله خذ ثلاث دقايق رح وتعال {message.author.mention}"
            )
            try:
                await message.author.timeout(timedelta(minutes=3), reason="نقطه")
            except discord.Forbidden:
                await message.channel.send("ما أقدر أعطيه تايم، رتبتي أقل منه أو ما عندي صلاحية.")
            dot_count[uid] = 0

    await bot.process_commands(message)

@bot.command()
@commands.has_permissions(manage_channels=True)
async def lock(ctx):
    overwrite = ctx.channel.overwrites_for(ctx.guild.default_role)
    overwrite.send_messages = False
    await ctx.channel.set_permissions(ctx.guild.default_role, overwrite=overwrite)
    await ctx.send("🔒 تم قفل الشات")

@bot.command()
@commands.has_permissions(manage_channels=True)
async def unlock(ctx):
    overwrite = ctx.channel.overwrites_for(ctx.guild.default_role)
    overwrite.send_messages = None
    await ctx.channel.set_permissions(ctx.guild.default_role, overwrite=overwrite)
    await ctx.send("🔓 تم فتح الشات")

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

bot.run(os.environ["TOKEN"])
