import discord
from discord.ext import commands
import json
import os
from datetime import datetime

# ---------- KONFIGURATION ----------
TOKEN = "DEIN_BOT_TOKEN_HIER"

# Kategorie-ID für Tickets (erstelle eine Kategorie "Tickets")
TICKET_CATEGORY_ID = 123456789012345679  # Ersetzen!

# Rollen-ID für Support-Mitarbeiter
SUPPORT_ROLE_ID = 123456789012345680  # Ersetzen!

# Kanal-ID, wo das Ticket-Panel erscheinen soll (z.B. #ticket-erstellen)
TICKET_PANEL_CHANNEL_ID = 123456789012345681  # Ersetzen!

# Ticket-Name-Format: ticket-username
TICKET_PREFIX = "ticket-"

# ---------- BOT INITIALISIEREN ----------
intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)

# ---------- TICKET-SYSTEM ----------
class TicketSystem:
    def __init__(self):
        self.active_tickets = {}
        self.load_tickets()

    def load_tickets(self):
        """Lädt aktive Tickets aus JSON-Datei"""
        if os.path.exists("tickets.json"):
            with open("tickets.json", "r", encoding="utf-8") as f:
                data = json.load(f)
                self.active_tickets = data.get("active", {})

    def save_tickets(self):
        """Speichert aktive Tickets in JSON-Datei"""
        with open("tickets.json", "w", encoding="utf-8") as f:
            json.dump({"active": self.active_tickets}, f, indent=4, ensure_ascii=False)

    def add_ticket(self, channel_id, user_id, username):
        """Fügt ein neues Ticket hinzu"""
        self.active_tickets[str(channel_id)] = {
            "user_id": user_id,
            "username": username,
            "created_at": datetime.now().isoformat()
        }
        self.save_tickets()

    def remove_ticket(self, channel_id):
        """Entfernt ein geschlossenes Ticket"""
        if str(channel_id) in self.active_tickets:
            del self.active_tickets[str(channel_id)]
            self.save_tickets()

    def has_open_ticket(self, user_id):
        """Prüft, ob ein User bereits ein offenes Ticket hat"""
        for ticket in self.active_tickets.values():
            if ticket["user_id"] == user_id:
                return True
        return False

ticket_system = TicketSystem()

# ---------- TICKET PANEL SENDEN ----------
@bot.command(name="setup_tickets")
@commands.has_permissions(administrator=True)
async def setup_tickets(ctx):
    """Sendet das Ticket-Panel in den konfigurierten Kanal"""
    channel = bot.get_channel(TICKET_PANEL_CHANNEL_ID)
    if not channel:
        await ctx.send(f"❌ Kanal mit ID {TICKET_PANEL_CHANNEL_ID} nicht gefunden!")
        await ctx.send("📌 So findest du die Kanal-ID:\n1. Entwicklermodus aktivieren\n2. Rechtsklick auf den Kanal\n3. 'ID kopieren'")
        return

    # Prüfen, ob die Kategorie existiert
    category = ctx.guild.get_channel(TICKET_CATEGORY_ID)
    if not category:
        await ctx.send(f"❌ Ticket-Kategorie mit ID {TICKET_CATEGORY_ID} nicht gefunden!")
        await ctx.send("📌 Erstelle zuerst eine Kategorie 'Tickets' und kopiere die ID.")
        return

    # Prüfen, ob die Support-Rolle existiert
    support_role = ctx.guild.get_role(SUPPORT_ROLE_ID)
    if not support_role:
        await ctx.send(f"❌ Support-Rolle mit ID {SUPPORT_ROLE_ID} nicht gefunden!")
        await ctx.send("📌 Erstelle zuerst eine Rolle 'Support' und kopiere die ID.")
        return

    embed = discord.Embed(
        title="🎫 Support-Ticket System",
        description="Brauchst du Hilfe? Erstelle ein Ticket und unser Team kümmert sich um dich!",
        color=discord.Color.blue()
    )
    embed.add_field(name="📌 So funktioniert's:", 
                    value="1️⃣ Klicke auf 'Ticket erstellen'\n2️⃣ Ein privater Kanal wird erstellt\n3️⃣ Beschreibe dein Anliegen\n4️⃣ Das Support-Team wird dir helfen",
                    inline=False)
    embed.add_field(name="⏰ Verfügbarkeit:", 
                    value="Unser Support-Team ist bestrebt, dir so schnell wie möglich zu helfen.",
                    inline=False)
    embed.set_footer(text="Dein Support-Team 💙")
    
    view = TicketCreateView()
    
    # Alte Nachrichten löschen (optional)
    async for message in channel.history(limit=10):
        if message.author == bot.user:
            await message.delete()
    
    await channel.send(embed=embed, view=view)
    await ctx.send("✅ Ticket-Panel wurde erfolgreich gesendet!")

# ---------- TICKET BUTTONS ----------
class TicketCreateView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="🎫 Ticket erstellen", style=discord.ButtonStyle.primary, custom_id="create_ticket", emoji="🎫")
    async def create_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        # Prüfen, ob User schon ein Ticket hat
        if ticket_system.has_open_ticket(interaction.user.id):
            await interaction.response.send_message("❌ Du hast bereits ein offenes Ticket! Bitte schließe dein aktuelles Ticket, bevor du ein neues erstellst.", ephemeral=True)
            return

        # Kategorie holen
        category = interaction.guild.get_channel(TICKET_CATEGORY_ID)
        if not category:
            await interaction.response.send_message("❌ Ticket-Kategorie nicht gefunden! Bitte kontaktiere einen Administrator.", ephemeral=True)
            return

        # Support-Rolle holen
        support_role = interaction.guild.get_role(SUPPORT_ROLE_ID)
        if not support_role:
            await interaction.response.send_message("❌ Support-Rolle nicht gefunden! Bitte kontaktiere einen Administrator.", ephemeral=True)
            return

        # Berechtigungen für den Ticket-Kanal
        overwrites = {
            interaction.guild.default_role: discord.PermissionOverwrite(view_channel=False, read_messages=False),
            interaction.user: discord.PermissionOverwrite(view_channel=True, read_messages=True, send_messages=True, attach_files=True, embed_links=True),
            support_role: discord.PermissionOverwrite(view_channel=True, read_messages=True, send_messages=True, manage_messages=True, manage_channels=True)
        }

        # Ticket-Kanal erstellen
        ticket_name = f"{TICKET_PREFIX}{interaction.user.name}".lower()
        
        # Falls Name schon existiert, Nummer anhängen
        existing_channel = discord.utils.get(category.text_channels, name=ticket_name)
        if existing_channel:
            ticket_name = f"{TICKET_PREFIX}{interaction.user.name}-{interaction.user.discriminator}".lower()
        
        ticket_channel = await category.create_text_channel(
            name=ticket_name,
            overwrites=overwrites,
            topic=f"🎫 Ticket von {interaction.user.name} | Erstellt: {datetime.now().strftime('%d.%m.%Y %H:%M')}",
            reason=f"Ticket erstellt von {interaction.user.name}"
        )

        # Ticket speichern
        ticket_system.add_ticket(ticket_channel.id, interaction.user.id, interaction.user.name)

        # Willkommensnachricht im Ticket
        embed = discord.Embed(
            title="🎫 Willkommen in deinem Support-Ticket!",
            description=f"Hallo {interaction.user.mention},\n\nUnser Support-Team wurde benachrichtigt.\n\n**Bitte beschreibe dein Anliegen möglichst genau:**\n• Was ist das Problem?\n• Seit wann besteht es?\n• Gibt es Fehlermeldungen?",
            color=discord.Color.green()
        )
        embed.add_field(name="📌 Wichtig:", value="Dieser Kanal ist privat – nur du und das Support-Team können ihn sehen.", inline=False)
        embed.set_footer(text="Klicke auf 'Ticket schließen', wenn dein Problem gelöst ist.")
        
        view = TicketCloseView(ticket_channel.id)
        await ticket_channel.send(embed=embed, view=view)
        
        # Support-Team benachrichtigen
        await ticket_channel.send(f"{support_role.mention} - Ein neues Ticket wurde erstellt!")

        # Bestätigung an den User
        await interaction.response.send_message(f"✅ Ticket erstellt: {ticket_channel.mention}\nDas Support-Team wird sich bald um dich kümmern.", ephemeral=True)

# ---------- TICKET SCHLIESSEN ----------
class TicketCloseView(discord.ui.View):
    def __init__(self, channel_id):
        super().__init__(timeout=None)
        self.channel_id = channel_id

    @discord.ui.button(label="🔒 Ticket schließen", style=discord.ButtonStyle.danger, custom_id="close_ticket", emoji="🔒")
    async def close_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        channel = interaction.guild.get_channel(self.channel_id)
        if not channel:
            await interaction.response.send_message("❌ Kanal nicht gefunden!", ephemeral=True)
            return

        # Ticket-Informationen holen
        ticket_info = ticket_system.active_tickets.get(str(self.channel_id))
        if not ticket_info:
            await interaction.response.send_message("❌ Ticket nicht gefunden!", ephemeral=True)
            return

        user_id = ticket_info["user_id"]
        support_role = interaction.guild.get_role(SUPPORT_ROLE_ID)
        
        # Prüfen, ob User berechtigt ist (Ticket-Ersteller oder Support)
        is_author = interaction.user.id == user_id
        is_support = support_role in interaction.user.roles
        
        if not is_author and not is_support:
            await interaction.response.send_message("❌ Nur der Ticket-Ersteller oder Support-Mitarbeiter können dieses Ticket schließen!", ephemeral=True)
            return

        # Bestätigungs-Dialog
        class ConfirmView(discord.ui.View):
            def __init__(self, parent, bot_user):
                super().__init__(timeout=30)
                self.parent = parent
                self.bot_user = bot_user

            @discord.ui.button(label="✅ Ja, Ticket schließen", style=discord.ButtonStyle.success)
            async def confirm(self, confirm_interaction: discord.Interaction, confirm_button: discord.ui.Button):
                await confirm_interaction.response.defer()
                await self.parent._close_ticket(confirm_interaction, channel, ticket_info, is_author, is_support)
                self.stop()

            @discord.ui.button(label="❌ Nein, abbrechen", style=discord.ButtonStyle.secondary)
            async def cancel(self, cancel_interaction: discord.Interaction, cancel_button: discord.ui.Button):
                await cancel_interaction.response.send_message("❌ Ticket-Schließen abgebrochen.", ephemeral=True)
                self.stop()

        view = ConfirmView(self, interaction.user)
        await interaction.response.send_message("⚠️ **Bist du sicher, dass du dieses Ticket schließen möchtest?**\nDas Ticket wird danach gelöscht.", view=view, ephemeral=True)

    async def _close_ticket(self, interaction, channel, ticket_info, is_author, is_support):
        user = interaction.guild.get_member(ticket_info["user_id"])
        
        # Log-Nachricht an den User senden (wenn möglich)
        if user and is_support:
            try:
                log_embed = discord.Embed(
                    title="📝 Ticket wurde geschlossen",
                    description=f"Dein Ticket `{channel.name}` wurde von {interaction.user.mention} geschlossen.\n\nVielen Dank, dass du unseren Support genutzt hast! 💙",
                    color=discord.Color.red()
                )
                await user.send(embed=log_embed)
            except:
                pass

        # Transkript erstellen (optional)
        messages = []
        async for message in channel.history(limit=200, oldest_first=True):
            messages.append(f"[{message.created_at.strftime('%d.%m.%Y %H:%M:%S')}] {message.author.name}: {message.content}")
        
        if messages and user:
            transcript = "\n".join(messages)
            if len(transcript) > 1900:
                transcript = transcript[:1900] + "\n...(Nachricht zu lang, gekürzt)"
            
            try:
                await user.send(f"📄 **Transkript deines Tickets `{channel.name}`:**\n```\n{transcript}\n```")
            except:
                pass

        # Ticket aus dem System entfernen
        ticket_system.remove_ticket(channel.id)
        
        # Kanal löschen
        await channel.delete()
        
        try:
            await interaction.followup.send("✅ Ticket wurde erfolgreich geschlossen und gelöscht.", ephemeral=True)
        except:
            pass

# ---------- ADMIN BEFEHLE ----------
@bot.command(name="add_support")
@commands.has_permissions(administrator=True)
async def add_support(ctx, member: discord.Member):
    """Fügt einem User die Support-Rolle hinzu"""
    role = ctx.guild.get_role(SUPPORT_ROLE_ID)
    if not role:
        await ctx.send("❌ Support-Rolle nicht gefunden! Bitte trage die richtige ID in der Konfiguration ein.")
        return
    
    if role in member.roles:
        await ctx.send(f"⚠️ {member.mention} hat bereits die Support-Rolle!")
        return
    
    await member.add_roles(role)
    await ctx.send(f"✅ {member.mention} wurde zur Support-Rolle hinzugefügt!")

@bot.command(name="remove_support")
@commands.has_permissions(administrator=True)
async def remove_support(ctx, member: discord.Member):
    """Entfernt die Support-Rolle von einem User"""
    role = ctx.guild.get_role(SUPPORT_ROLE_ID)
    if not role:
        await ctx.send("❌ Support-Rolle nicht gefunden!")
        return
    
    if role not in member.roles:
        await ctx.send(f"⚠️ {member.mention} hat gar nicht die Support-Rolle!")
        return
    
    await member.remove_roles(role)
    await ctx.send(f"✅ {member.mention} wurde von der Support-Rolle entfernt!")

@bot.command(name="ticket_stats")
@commands.has_permissions(administrator=True)
async def ticket_stats(ctx):
    """Zeigt Statistiken zu aktiven Tickets an"""
    active_count = len(ticket_system.active_tickets)
    
    embed = discord.Embed(
        title="📊 Ticket-Statistiken",
        color=discord.Color.blue()
    )
    embed.add_field(name="Aktive Tickets", value=str(active_count), inline=True)
    
    if active_count > 0:
        ticket_list = []
        for channel_id, info in ticket_system.active_tickets.items():
            channel = ctx.guild.get_channel(int(channel_id))
            if channel:
                ticket_list.append(f"{channel.mention} - von {info['username']}")
            else:
                ticket_list.append(f"Unbekannter Kanal - von {info['username']}")
        
        embed.add_field(name="Offene Tickets", value="\n".join(ticket_list[:10]), inline=False)
        if active_count > 10:
            embed.set_footer(text=f"Und {active_count - 10} weitere...")
    
    await ctx.send(embed=embed)

@bot.command(name="clear_tickets")
@commands.has_permissions(administrator=True)
async def clear_tickets(ctx):
    """Löscht ALLE Ticket-Kanäle (Vorsicht!)"""
    confirm_channel = await ctx.send("⚠️ **ACHTUNG!** Bist du SICHER, dass du ALLE Ticket-Kanäle löschen möchtest? Das kann nicht rückgängig gemacht werden.\nSchreibe `ALLE TICKETS LÖSCHEN` innerhalb von 30 Sekunden.")
    
    def check(m):
        return m.author == ctx.author and m.content == "ALLE TICKETS LÖSCHEN"
    
    try:
        await bot.wait_for("message", timeout=30.0, check=check)
    except:
        await ctx.send("❌ Abgebrochen.")
        return
    
    category = ctx.guild.get_channel(TICKET_CATEGORY_ID)
    if not category:
        await ctx.send("❌ Ticket-Kategorie nicht gefunden!")
        return
    
    deleted = 0
    for channel in category.text_channels:
        if channel.name.startswith(TICKET_PREFIX):
            await channel.delete()
            deleted += 1
    
    ticket_system.active_tickets = {}
    ticket_system.save_tickets()
    
    await ctx.send(f"✅ {deleted} Ticket-Kanäle wurden gelöscht.")

# ---------- EVENT: BEI READY ----------
@bot.event
async def on_ready():
    print(f"✅ {bot.user.name} ist online!")
    print(f"🎫 Ticket-System bereit")
    print(f"📊 Aktive Tickets: {len(ticket_system.active_tickets)}")
    print(f"🆔 Bot-ID: {bot.user.id}")
    print("-" * 50)

# ---------- BOT STARTEN ----------
if __name__ == "__main__":
    bot.run(TOKEN)