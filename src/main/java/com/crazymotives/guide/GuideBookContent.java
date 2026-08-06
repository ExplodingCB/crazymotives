package com.crazymotives.guide;

import net.minecraft.ChatFormatting;
import net.minecraft.network.chat.Component;
import net.minecraft.network.chat.MutableComponent;
import net.minecraft.server.network.Filterable;
import net.minecraft.world.item.component.WrittenBookContent;

import java.util.ArrayList;
import java.util.List;

/**
 * The text of the Crazymotives Rail Manual.
 *
 * <p>A vanilla book page fits roughly 14 lines of about 19 characters, so every
 * line below is written short on purpose and the manual simply uses more pages.
 * Nothing here touches a registry, so it is safe to build during class
 * initialisation.
 */
public final class GuideBookContent {

	public static final String TITLE = "Crazymotives Manual";
	public static final String AUTHOR = "The Crazymotives Crew";

	private GuideBookContent() {
	}

	/** Builds the immutable written-book-content component for the guide. */
	public static WrittenBookContent build() {
		List<Filterable<Component>> pages = new ArrayList<>();
		for (Component page : allPages()) {
			pages.add(Filterable.passThrough(page));
		}
		// generation 0 = "Original"; resolved = true so the server never tries to
		// re-resolve selectors in text we already know is plain.
		return new WrittenBookContent(Filterable.passThrough(TITLE), AUTHOR, 0, List.copyOf(pages), true);
	}

	private static List<Component> allPages() {
		List<Component> pages = new ArrayList<>(List.of(
		page(
				line(),
				line(t("  Crazymotives", ChatFormatting.BOLD, ChatFormatting.DARK_RED)),
				line(t("   Rail Manual", ChatFormatting.BOLD, ChatFormatting.DARK_RED)),
				line(),
				line(t(" ~-~-~-~-~-~-~", ChatFormatting.GOLD)),
				line(),
				line(t("  A field guide")),
				line(t("  to going very")),
				line(t("  fast on rails.")),
				line(),
				line(t(" ~-~-~-~-~-~-~", ChatFormatting.GOLD)),
				line(),
				line(t("  Keep it - it", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC)),
				line(t("  explains all.", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC))),
		page(
				line(t("   CONTENTS", ChatFormatting.BOLD, ChatFormatting.DARK_RED)),
				line(),
				line(t(" 3 The Big Idea")),
				line(t(" 4 The Carts")),
				line(t(" 6 Cart Recipes")),
				line(t(" 8 Early Rails")),
				line(t("11 High-Speed Rail")),
				line(t("13 Ballast")),
				line(t("15 Speed Chart")),
				line(t("16 Station")),
				line(t("19 Junction Rail")),
				line(t("20 Dest. Tags")),
				line(t("25 Config")),
				line(t("26 Tips & Traps"))),
		page(
				line(t("  THE BIG IDEA", ChatFormatting.BOLD, ChatFormatting.DARK_RED)),
				line(),
				line(t("A better "), t("cart", ChatFormatting.BOLD, ChatFormatting.DARK_GREEN)),
				line(t("raises how fast")),
				line(t("you "), t("can", ChatFormatting.BOLD), t(" go.")),
				line(),
				line(t("Better "), t("track", ChatFormatting.BOLD, ChatFormatting.DARK_BLUE)),
				line(t("decides how much")),
				line(t("of that you")),
				line(t("actually "), t("get", ChatFormatting.BOLD), t(".")),
				line(),
				line(t("You want both.", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC))),
		page(
				line(t("   THE CARTS", ChatFormatting.BOLD, ChatFormatting.DARK_RED)),
				line(),
				line(t("Four new carts.")),
				line(t("Each has a speed")),
				line(t("multiplier", ChatFormatting.DARK_GREEN), t(" and a")),
				line(t("hard "), t("ceiling", ChatFormatting.DARK_RED), t(" in")),
				line(t("blocks per tick")),
				line(t("(b/t).")),
				line(),
				line(t("A vanilla cart")),
				line(t("tops out around")),
				line(t("0.40 b/t, so 1.0")),
				line(t("b/t is 2.5x that")),
				line(t("of vanilla."))),
		page(
				line(t("  TIER TABLE", ChatFormatting.BOLD, ChatFormatting.DARK_RED)),
				line(),
				line(t("Wooden", ChatFormatting.BOLD, ChatFormatting.DARK_GRAY)),
				line(t("  0.75x  cap 1.0")),
				line(t("Golden", ChatFormatting.BOLD, ChatFormatting.GOLD)),
				line(t("  5x     cap 4.0")),
				line(t("Diamond", ChatFormatting.BOLD, ChatFormatting.DARK_AQUA)),
				line(t("  8x     cap 6.0")),
				line(t("Netherite", ChatFormatting.BOLD, ChatFormatting.DARK_PURPLE)),
				line(t("  12x    cap 8.0")),
				line(),
				line(t("The wooden cart", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC)),
				line(t("is SLOWER than", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC)),
				line(t("vanilla. Sorry.", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC))),
		page(
				line(t(" CART RECIPES", ChatFormatting.BOLD, ChatFormatting.DARK_RED)),
				line(),
				line(t("Wooden", ChatFormatting.BOLD, ChatFormatting.DARK_GRAY)),
				line(t(" L.L")),
				line(t(" LLL    L=logs")),
				line(),
				line(t("Golden", ChatFormatting.BOLD, ChatFormatting.GOLD)),
				line(t(" GDG")),
				line(t(" GGG    G=gold")),
				line(t("        D=diamond")),
				line(),
				line(t("5 logs - not", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC)),
				line(t("planks!", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC))),
		page(
				line(t("CART RECIPES 2", ChatFormatting.BOLD, ChatFormatting.DARK_RED)),
				line(),
				line(t("Diamond", ChatFormatting.BOLD, ChatFormatting.DARK_AQUA)),
				line(t(" D.D")),
				line(t(" DHD    D=diamond")),
				line(t("        H=heavy")),
				line(t("          core")),
				line(),
				line(t("Netherite", ChatFormatting.BOLD, ChatFormatting.DARK_PURPLE)),
				line(t(" N.N")),
				line(t(" NSN    N=neth.")),
				line(t("          ingot")),
				line(t("        S=nether")),
				line(t("          star"))),
		page(
				line(t("  EARLY RAILS", ChatFormatting.BOLD, ChatFormatting.DARK_RED)),
				line(),
				line(t("Trade speed for")),
				line(t("what you can")),
				line(t("actually build.")),
				line(),
				line(t("Wooden Rail", ChatFormatting.BOLD, ChatFormatting.DARK_GREEN)),
				line(t(" P.P")),
				line(t(" PSP   P=planks")),
				line(t(" P.P   S=stick")),
				line(t("       -> 16")),
				line(),
				line(t("No ore at all. A")),
				line(t("normal rail, but"))),
		page(
				line(t(" EARLY RAILS 2", ChatFormatting.BOLD, ChatFormatting.DARK_RED)),
				line(),
				line(t("carts cap at "), t("60%", ChatFormatting.BOLD)),
				line(t("of a normal rail.")),
				line(t("(0.11 b/t vs 0.19", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC)),
				line(t("for a wooden cart)", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC)),
				line(),
				line(t("Copper Powered", ChatFormatting.BOLD, ChatFormatting.GOLD)),
				line(t(" C.C")),
				line(t(" CSC   C=copper")),
				line(t(" CRC   S=stick")),
				line(t("       R=redstone")),
				line(t("       -> 6")),
				line(t("Copper is common.", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC))),
		page(
				line(t("THE RAIL LADDER", ChatFormatting.BOLD, ChatFormatting.DARK_RED)),
				line(),
				line(t("Copper is a real")),
				line(t("powered rail:")),
				line(t("boosts when")),
				line(t("powered, brakes")),
				line(t("when not. Caps at")),
				line(t("80%", ChatFormatting.BOLD), t(" of normal.")),
				line(),
				line(t("Netherite cart,", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC)),
				line(t("powered rails:", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC)),
				line(t(" copper     3.90", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC)),
				line(t(" gold       4.86", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC)),
				line(t(" high-speed 8.34", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC))),
		page(
				line(t("HIGH-SPEED RAIL", ChatFormatting.BOLD, ChatFormatting.DARK_RED)),
				line(),
				line(t("Acts like a")),
				line(t("powered rail: it")),
				line(t("needs redstone")),
				line(t("to push carts.")),
				line(),
				line(t("On it a cart may")),
				line(t("use "), t("100%", ChatFormatting.BOLD, ChatFormatting.DARK_GREEN), t(" of its")),
				line(t("ceiling - the")),
				line(t("fastest track in")),
				line(t("the mod.")),
				line(),
				line(t("It glows when", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC))),
		page(
				line(t("HIGH-SPEED RAIL", ChatFormatting.BOLD, ChatFormatting.DARK_RED)),
				line(),
				line(t("powered.", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC)),
				line(),
				line(t("Recipe -> 64", ChatFormatting.BOLD)),
				line(t(" I.I")),
				line(t(" ISI    I=iron")),
				line(t(" I.I      block")),
				line(t("        S=stick")),
				line(),
				line(t("Six iron blocks", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC)),
				line(t("is a lot, but it", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC)),
				line(t("makes 64 rails.", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC))),
		page(
				line(t("    BALLAST", ChatFormatting.BOLD, ChatFormatting.DARK_RED)),
				line(),
				line(t("Real railways sit")),
				line(t("on a bed of")),
				line(t("stones. So do")),
				line(t("these.")),
				line(),
				line(t("Put "), t("gravel", ChatFormatting.BOLD, ChatFormatting.DARK_GREEN), t(" DIRECTLY")),
				line(t("under a rail:")),
				line(),
				line(t("1 layer -> "), t("65%", ChatFormatting.BOLD)),
				line(t("2 layers-> "), t("80%", ChatFormatting.BOLD)),
				line(),
				line(t("of the cart's cap."))),
		page(
				line(t("   BALLAST 2", ChatFormatting.BOLD, ChatFormatting.DARK_RED)),
				line(),
				line(t("Ballast works on")),
				line(t("plain rails, so a")),
				line(t("long gravel bed")),
				line(t("is the cheap way")),
				line(t("to run fast.")),
				line(),
				line(t("Datapacks can add")),
				line(t("their own ballast")),
				line(t("blocks with the")),
				line(t("block tag")),
				line(t("#crazymotives:", ChatFormatting.DARK_BLUE)),
				line(t("  ballast", ChatFormatting.DARK_BLUE))),
		page(
				line(t("  SPEED CHART", ChatFormatting.BOLD, ChatFormatting.DARK_RED)),
				line(),
				line(t("blocks/tick", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC)),
				line(t("plain gr1 gr2 HSR", ChatFormatting.BOLD)),
				line(t("Wooden", ChatFormatting.BOLD, ChatFormatting.DARK_GRAY)),
				line(t(" .36 .66 .86 1.0")),
				line(t("Golden", ChatFormatting.BOLD, ChatFormatting.GOLD)),
				line(t("2.06 2.66 3.26 4.0")),
				line(t("Diamond", ChatFormatting.BOLD, ChatFormatting.DARK_AQUA)),
				line(t("3.26 3.96 4.86 6.0")),
				line(t("Netherite", ChatFormatting.BOLD, ChatFormatting.DARK_PURPLE)),
				line(t("4.86 5.26 6.46 8.0")),
				line(),
				line(t("vanilla = 0.40", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC)))));
		stationPages(pages);
		pages.addAll(List.of(
		page(
				line(t(" JUNCTION RAIL", ChatFormatting.BOLD, ChatFormatting.DARK_RED)),
				line(),
				line(t("A switch that")),
				line(t("routes carts by")),
				line(t("DESTINATION", ChatFormatting.BOLD, ChatFormatting.DARK_GREEN), t(", not")),
				line(t("just redstone.")),
				line(),
				line(t("Recipe -> 6", ChatFormatting.BOLD)),
				line(t(" I.I")),
				line(t(" ICI    I=iron")),
				line(t(" I.I      ingot")),
				line(t("        C=compar")),
				line(t("          -ator"))),
		page(
				line(t("DESTINATION TAG", ChatFormatting.BOLD, ChatFormatting.DARK_RED)),
				line(),
				line(t("Shapeless:")),
				line(t("paper + 1 iron")),
				line(t("nugget.")),
				line(),
				line(t("Then "), t("NAME IT IN", ChatFormatting.BOLD, ChatFormatting.DARK_RED)),
				line(t("AN ANVIL", ChatFormatting.BOLD, ChatFormatting.DARK_RED), t(". The")),
				line(t("name you give it")),
				line(t("IS the")),
				line(t("destination.")),
				line(),
				line(t("Unnamed tags do", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC)),
				line(t("nothing at all.", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC))),
		page(
				line(t("  USING TAGS", ChatFormatting.BOLD, ChatFormatting.DARK_RED)),
				line(),
				line(t("With a named tag:")),
				line(),
				line(t("Right-click a", ChatFormatting.BOLD, ChatFormatting.DARK_GREEN)),
				line(t("minecart", ChatFormatting.BOLD, ChatFormatting.DARK_GREEN), t(" - that")),
				line(t("cart now heads")),
				line(t("for that name.")),
				line(t("Chat confirms it.")),
				line(),
				line(t("Right-click a", ChatFormatting.BOLD, ChatFormatting.DARK_BLUE)),
				line(t("junction", ChatFormatting.BOLD, ChatFormatting.DARK_BLUE), t(" - binds")),
				line(t("that name to the")),
				line(t("way YOU face."))),
		page(
				line(t(" USING TAGS 2", ChatFormatting.BOLD, ChatFormatting.DARK_RED)),
				line(),
				line(t("Sneak", ChatFormatting.BOLD), t(" + right-")),
				line(t("click a junction")),
				line(t("with the tag to")),
				line(t("remove that")),
				line(t("binding again.")),
				line(),
				line(t("Empty hand", ChatFormatting.BOLD), t(" on a")),
				line(t("junction cycles")),
				line(t("its redstone exit")),
				line(t("N > E > S > W >")),
				line(t("off."))),
		page(
				line(t("  WHICH WAY?", ChatFormatting.BOLD, ChatFormatting.DARK_RED)),
				line(),
				line(t("A junction picks")),
				line(t("in this order:")),
				line(),
				line(t("1. ", ChatFormatting.BOLD), t("Destination", ChatFormatting.DARK_GREEN)),
				line(t("   binding that")),
				line(t("   matches the")),
				line(t("   cart.")),
				line(t("2. ", ChatFormatting.BOLD), t("Redstone", ChatFormatting.DARK_RED), t(" exit")),
				line(t("   (only while")),
				line(t("   powered).")),
				line(t("3. Plain vanilla")),
				line(t("   rail rules."))),
		page(
				line(t("  SPRING-BACK", ChatFormatting.BOLD, ChatFormatting.DARK_RED)),
				line(),
				line(t("A junction")),
				line(t("remembers its")),
				line(t("resting shape and")),
				line(t("snaps back once")),
				line(t("the cart has")),
				line(t("cleared it.")),
				line(),
				line(t("So a tagged cart")),
				line(t("can peel off a")),
				line(t("main line without")),
				line(t("derailing the")),
				line(t("carts behind it."))),
		page(
				line(t("    CONFIG", ChatFormatting.BOLD, ChatFormatting.DARK_RED)),
				line(),
				line(t("config/")),
				line(t("crazymotives.json", ChatFormatting.DARK_BLUE)),
				line(t("is written on the")),
				line(t("first run.")),
				line(),
				line(t("Every multiplier")),
				line(t("here, plus the")),
				line(t("global cap")),
				line(t("maxBlocksPerTick", ChatFormatting.DARK_BLUE)),
				line(t("can be changed.")),
				line(),
				line(t("Mod Menu has a", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC))),
		page(
				line(t("  TIPS & TRAPS", ChatFormatting.BOLD, ChatFormatting.DARK_RED)),
				line(),
				line(t("screen for it too.", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC)),
				line(),
				line(t("* Track bonuses")),
				line(t("  do NOT stack:")),
				line(t("  the best one")),
				line(t("  on the block")),
				line(t("  wins.")),
				line(),
				line(t("* A fast cart on")),
				line(t("  plain rail is")),
				line(t("  wasted. Lay")),
				line(t("  gravel!"))),
		page(
				line(t("  TIPS & TRAPS", ChatFormatting.BOLD, ChatFormatting.DARK_RED)),
				line(),
				line(t("* Keep the chunks")),
				line(t("  loaded. A cart")),
				line(t("  cannot outrun")),
				line(t("  chunk loading.")),
				line(),
				line(t("* High-speed rail")),
				line(t("  still needs")),
				line(t("  redstone to")),
				line(t("  accelerate.")),
				line(),
				line(t("* Curves and hills")),
				line(t("  bleed speed."))),
		page(
				line(t("  TIPS & TRAPS", ChatFormatting.BOLD, ChatFormatting.DARK_RED)),
				line(),
				line(t("* Gravel under a")),
				line(t("  wooden or copper")),
				line(t("  rail does NOT")),
				line(t("  help. A slow")),
				line(t("  rail caps the")),
				line(t("  whole track.")),
				line(),
				line(t("* Lost this book?")),
				line(t("  Craft another:")),
				line(t("  1 book + any")),
				line(t("  minecart,")),
				line(t("  shapeless."))),
		page(
				line(),
				line(t(" ~-~-~-~-~-~-~", ChatFormatting.GOLD)),
				line(),
				line(t("  Safe travels,", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC)),
				line(t("  and mind the", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC)),
				line(t("  gap.", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC)),
				line(),
				line(t(" ~-~-~-~-~-~-~", ChatFormatting.GOLD)),
				line(),
				line(t("   - The", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC)),
				line(t("   Crazymotives", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC)),
				line(t("   Crew", ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC)))));
		return pages;
	}

	// ------------------------------------------------------------------
	// The Minecart Station chapter lives entirely in this one method so it
	// can be dropped in a single edit if the block ever goes away.
	// ------------------------------------------------------------------
	private static void stationPages(List<Component> pages) {
		pages.addAll(List.of(
				page(
					line(t("MINECART STATION", ChatFormatting.BOLD, ChatFormatting.DARK_RED)),
					line(),
					line(t("A platform block.")),
					line(t("Place it "), t("UNDER", ChatFormatting.BOLD), t(" a")),
					line(t("rail (or beside")),
					line(t("one at the same")),
					line(t("height).")),
					line(),
					line(t("Unpowered", ChatFormatting.BOLD, ChatFormatting.DARK_RED), t(" it")),
					line(t("catches a cart")),
					line(t("and holds it.")),
					line(),
					line(t("Powered", ChatFormatting.BOLD, ChatFormatting.DARK_GREEN), t(" it fires")),
					line(t("the cart off in"))),
				page(
					line(t("  STATION 2", ChatFormatting.BOLD, ChatFormatting.DARK_RED)),
					line(),
					line(t("the direction it")),
					line(t("FACES - set by")),
					line(t("the way you look")),
					line(t("when you place")),
					line(t("it. The arrow on")),
					line(t("the front points")),
					line(t("that way.")),
					line(),
					line(t("It gives a full")),
					line(t("comparator", ChatFormatting.DARK_BLUE), t(" signal")),
					line(t("while holding a")),
					line(t("cart, so you can"))),
				page(
					line(t("  STATION 3", ChatFormatting.BOLD, ChatFormatting.DARK_RED)),
					line(),
					line(t("chain stations")),
					line(t("into a queue or")),
					line(t("an auto-dispatch")),
					line(t("loop.")),
					line(),
					line(t("Recipe", ChatFormatting.BOLD)),
					line(t(" I.I")),
					line(t(" IRI    I=iron")),
					line(t(" SSS    R=redst.")),
					line(t("          block")),
					line(t("        S=stone")))));
	}

	// ------------------------------------------------------------------ helpers

	/** Joins lines with newlines into a single page component. */
	private static Component page(Component... lines) {
		MutableComponent out = Component.empty();
		for (int i = 0; i < lines.length; i++) {
			if (i > 0) {
				out.append("\n");
			}
			out.append(lines[i]);
		}
		return out;
	}

	/** Joins styled runs into a single line. */
	private static Component line(Component... parts) {
		if (parts.length == 1) {
			return parts[0];
		}
		MutableComponent out = Component.empty();
		for (Component part : parts) {
			out.append(part);
		}
		return out;
	}

	private static Component t(String text, ChatFormatting... styles) {
		MutableComponent component = Component.literal(text);
		return styles.length == 0 ? component : component.withStyle(styles);
	}
}
