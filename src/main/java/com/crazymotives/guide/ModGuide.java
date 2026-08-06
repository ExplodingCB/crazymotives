package com.crazymotives.guide;

import com.crazymotives.CrazymotivesMod;
import com.mojang.serialization.Codec;
import net.fabricmc.fabric.api.attachment.v1.AttachmentRegistry;
import net.fabricmc.fabric.api.attachment.v1.AttachmentType;
import net.fabricmc.fabric.api.networking.v1.ServerPlayConnectionEvents;
import net.minecraft.core.Registry;
import net.minecraft.core.component.DataComponents;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Rarity;

/**
 * The Crazymotives Rail Manual: registration, and the "hand one out on first
 * join" hook.
 *
 * <p>Everything the guide needs is registered from here, so
 * {@code CrazymotivesMod} only has to call {@link #register()} once.
 */
public final class ModGuide {

	public static final ResourceKey<Item> GUIDE_BOOK_KEY = ResourceKey.create(
			Registries.ITEM,
			Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "guide_book"));

	/**
	 * The manual. The written-book content is a <em>default</em> component, so
	 * a plain {@code new ItemStack(GUIDE_BOOK)} is already a complete, readable
	 * book on both sides of the connection and nothing has to be synced.
	 */
	public static final Item GUIDE_BOOK = Registry.register(
			BuiltInRegistries.ITEM,
			GUIDE_BOOK_KEY,
			new GuideBookItem(new Item.Properties()
					.stacksTo(1)
					.rarity(Rarity.UNCOMMON)
					.component(DataComponents.WRITTEN_BOOK_CONTENT, GuideBookContent.build())
					.setId(GUIDE_BOOK_KEY)));

	/**
	 * Persistent per-player flag: {@code true} once the player has been handed
	 * their copy. Survives logout and, thanks to {@code copyOnDeath}, respawns
	 * and dimension changes - the book is given exactly once per player.
	 */
	public static final AttachmentType<Boolean> RECEIVED_GUIDE = AttachmentRegistry.<Boolean>builder()
			.persistent(Codec.BOOL)
			.copyOnDeath()
			.buildAndRegister(Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "received_guide"));

	private ModGuide() {
	}

	/** Registers the item and installs the first-join hook. */
	public static void register() {
		ServerPlayConnectionEvents.JOIN.register((handler, sender, server) -> giveOnFirstJoin(handler.getPlayer()));
	}

	private static void giveOnFirstJoin(ServerPlayer player) {
		if (player == null || Boolean.TRUE.equals(player.getAttached(RECEIVED_GUIDE))) {
			return;
		}
		player.setAttached(RECEIVED_GUIDE, Boolean.TRUE);

		ItemStack book = new ItemStack(GUIDE_BOOK);
		if (!player.addItem(book)) {
			// Inventory full: put it on the floor rather than eat it.
			player.drop(book, false);
		}
	}
}
