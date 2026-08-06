package com.crazymotives.cart;

import com.crazymotives.CrazymotivesMod;
import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.MinecartItem;

public final class ModCartItems {
	public static final ResourceKey<Item> WOODEN_MINECART_KEY = ResourceKey.create(
			Registries.ITEM,
			Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "wooden_minecart"));

	public static final ResourceKey<Item> DIAMOND_MINECART_KEY = ResourceKey.create(
			Registries.ITEM,
			Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "diamond_minecart"));

	public static final ResourceKey<Item> NETHERITE_MINECART_KEY = ResourceKey.create(
			Registries.ITEM,
			Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "netherite_minecart"));

	public static final Item WOODEN_MINECART = Registry.register(
			BuiltInRegistries.ITEM,
			WOODEN_MINECART_KEY,
			new MinecartItem(ModCarts.WOODEN_MINECART,
					new Item.Properties().stacksTo(1).setId(WOODEN_MINECART_KEY)));

	public static final Item DIAMOND_MINECART = Registry.register(
			BuiltInRegistries.ITEM,
			DIAMOND_MINECART_KEY,
			new MinecartItem(ModCarts.DIAMOND_MINECART,
					new Item.Properties().stacksTo(1).setId(DIAMOND_MINECART_KEY)));

	public static final Item NETHERITE_MINECART = Registry.register(
			BuiltInRegistries.ITEM,
			NETHERITE_MINECART_KEY,
			new MinecartItem(ModCarts.NETHERITE_MINECART,
					new Item.Properties().stacksTo(1).setId(NETHERITE_MINECART_KEY)));

	private ModCartItems() {
	}

	public static void register() {
	}
}
