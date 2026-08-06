package com.crazymotives.utility;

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
import net.minecraft.world.level.block.entity.BlockEntityType;
import net.minecraft.world.level.block.state.BlockBehaviour;

import java.util.Set;

/**
 * Registers the utility-rail blocks (brake, booster) and the signal tower
 * block entity. Called from {@link CrazymotivesMod#onInitialize()}.
 */
public final class ModUtility {

	// ---- resource keys ----

	public static final ResourceKey<Block> BRAKE_RAIL_KEY = ResourceKey.create(
			Registries.BLOCK,
			Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "brake_rail"));

	public static final ResourceKey<Block> BOOSTER_RAIL_KEY = ResourceKey.create(
			Registries.BLOCK,
			Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "booster_rail"));

	public static final ResourceKey<Block> SIGNAL_TOWER_KEY = ResourceKey.create(
			Registries.BLOCK,
			Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "signal_tower"));

	public static final ResourceKey<Item> BRAKE_RAIL_ITEM_KEY = ResourceKey.create(
			Registries.ITEM,
			Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "brake_rail"));

	public static final ResourceKey<Item> BOOSTER_RAIL_ITEM_KEY = ResourceKey.create(
			Registries.ITEM,
			Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "booster_rail"));

	public static final ResourceKey<Item> SIGNAL_TOWER_ITEM_KEY = ResourceKey.create(
			Registries.ITEM,
			Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "signal_tower"));

	public static final ResourceKey<BlockEntityType<?>> SIGNAL_TOWER_BE_KEY = ResourceKey.create(
			Registries.BLOCK_ENTITY_TYPE,
			Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "signal_tower"));

	// ---- blocks ----

	public static final Block BRAKE_RAIL = Registry.register(
			BuiltInRegistries.BLOCK,
			BRAKE_RAIL_KEY,
			new BrakeRailBlock(BlockBehaviour.Properties.ofFullCopy(Blocks.POWERED_RAIL)
					.setId(BRAKE_RAIL_KEY)));

	public static final Block BOOSTER_RAIL = Registry.register(
			BuiltInRegistries.BLOCK,
			BOOSTER_RAIL_KEY,
			new BoosterRailBlock(BlockBehaviour.Properties.ofFullCopy(Blocks.POWERED_RAIL)
					.setId(BOOSTER_RAIL_KEY)));

	public static final Block SIGNAL_TOWER = Registry.register(
			BuiltInRegistries.BLOCK,
			SIGNAL_TOWER_KEY,
			new SignalTowerBlock(BlockBehaviour.Properties.ofFullCopy(Blocks.IRON_BLOCK)
					.setId(SIGNAL_TOWER_KEY)));

	// ---- block entity type ----

	public static final BlockEntityType<SignalTowerBlockEntity> SIGNAL_TOWER_BLOCK_ENTITY = Registry.register(
			BuiltInRegistries.BLOCK_ENTITY_TYPE,
			SIGNAL_TOWER_BE_KEY,
			new BlockEntityType<>(SignalTowerBlockEntity::new, Set.of(SIGNAL_TOWER)));

	// ---- items ----

	public static final Item BRAKE_RAIL_ITEM = Registry.register(
			BuiltInRegistries.ITEM,
			BRAKE_RAIL_ITEM_KEY,
			new BlockItem(BRAKE_RAIL,
					new Item.Properties().setId(BRAKE_RAIL_ITEM_KEY)));

	public static final Item BOOSTER_RAIL_ITEM = Registry.register(
			BuiltInRegistries.ITEM,
			BOOSTER_RAIL_ITEM_KEY,
			new BlockItem(BOOSTER_RAIL,
					new Item.Properties().setId(BOOSTER_RAIL_ITEM_KEY)));

	public static final Item SIGNAL_TOWER_ITEM = Registry.register(
			BuiltInRegistries.ITEM,
			SIGNAL_TOWER_ITEM_KEY,
			new BlockItem(SIGNAL_TOWER,
					new Item.Properties().setId(SIGNAL_TOWER_ITEM_KEY)));

	private ModUtility() {
	}

	/** Forces the static initializer (and thus all registry calls) to run. */
	public static void register() {
	}
}
