package com.crazymotives;

import com.crazymotives.block.ModBlocks;
import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.item.BlockItem;
import net.minecraft.world.item.Item;

public final class ModItems {
	public static final ResourceKey<Item> GOLDEN_MINECART_KEY = ResourceKey.create(
			Registries.ITEM,
			Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "golden_minecart"));

	public static final Item GOLDEN_MINECART = Registry.register(
			BuiltInRegistries.ITEM,
			GOLDEN_MINECART_KEY,
			new GoldenMinecartItem(ModEntities.GOLDEN_MINECART,
					new Item.Properties().stacksTo(1).setId(GOLDEN_MINECART_KEY)));

	public static final ResourceKey<Item> HIGH_SPEED_RAIL_KEY = ResourceKey.create(
			Registries.ITEM,
			Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "high_speed_rail"));

	public static final Item HIGH_SPEED_RAIL = Registry.register(
			BuiltInRegistries.ITEM,
			HIGH_SPEED_RAIL_KEY,
			new BlockItem(ModBlocks.HIGH_SPEED_RAIL,
					new Item.Properties().setId(HIGH_SPEED_RAIL_KEY)));

	private ModItems() {
	}

	/** Forces the static initializer (and thus the registry calls) to run. */
	public static void register() {
	}
}
