package com.crazymotives.rails;

import com.crazymotives.CrazymotivesMod;
import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.item.BlockItem;
import net.minecraft.world.item.Item;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockBehaviour;

/** The early-game rails: wooden rail and copper powered rail. */
public final class ModRails {

	public static final ResourceKey<Block> WOODEN_RAIL_KEY = ResourceKey.create(
			Registries.BLOCK, Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "wooden_rail"));
	public static final Block WOODEN_RAIL = Registry.register(
			BuiltInRegistries.BLOCK, WOODEN_RAIL_KEY,
			new WoodenRailBlock(BlockBehaviour.Properties.ofFullCopy(Blocks.RAIL).setId(WOODEN_RAIL_KEY)));

	public static final ResourceKey<Item> WOODEN_RAIL_ITEM_KEY = ResourceKey.create(
			Registries.ITEM, Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "wooden_rail"));
	public static final Item WOODEN_RAIL_ITEM = Registry.register(
			BuiltInRegistries.ITEM, WOODEN_RAIL_ITEM_KEY,
			new BlockItem(WOODEN_RAIL, new Item.Properties().setId(WOODEN_RAIL_ITEM_KEY)));

	public static final ResourceKey<Block> COPPER_POWERED_RAIL_KEY = ResourceKey.create(
			Registries.BLOCK, Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "copper_powered_rail"));
	public static final Block COPPER_POWERED_RAIL = Registry.register(
			BuiltInRegistries.BLOCK, COPPER_POWERED_RAIL_KEY,
			new CopperPoweredRailBlock(BlockBehaviour.Properties.ofFullCopy(Blocks.POWERED_RAIL)
					.setId(COPPER_POWERED_RAIL_KEY)));

	public static final ResourceKey<Item> COPPER_POWERED_RAIL_ITEM_KEY = ResourceKey.create(
			Registries.ITEM, Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "copper_powered_rail"));
	public static final Item COPPER_POWERED_RAIL_ITEM = Registry.register(
			BuiltInRegistries.ITEM, COPPER_POWERED_RAIL_ITEM_KEY,
			new BlockItem(COPPER_POWERED_RAIL, new Item.Properties().setId(COPPER_POWERED_RAIL_ITEM_KEY)));

	private ModRails() {
	}

	/** Forces the static initializer (and thus the registry calls) to run. */
	public static void register() {
	}
}
