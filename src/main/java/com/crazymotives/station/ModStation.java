package com.crazymotives.station;

import java.util.Set;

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

/** Registration for the minecart station block, its item and its block entity. */
public final class ModStation {

	public static final ResourceKey<Block> STATION_BLOCK_KEY = ResourceKey.create(
			Registries.BLOCK,
			Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "station"));

	public static final Block STATION = Registry.register(
			BuiltInRegistries.BLOCK,
			STATION_BLOCK_KEY,
			new StationBlock(BlockBehaviour.Properties.ofFullCopy(Blocks.STONE)
					.strength(3.0f, 6.0f)
					.setId(STATION_BLOCK_KEY)));

	public static final ResourceKey<Item> STATION_ITEM_KEY = ResourceKey.create(
			Registries.ITEM,
			Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "station"));

	public static final Item STATION_ITEM = Registry.register(
			BuiltInRegistries.ITEM,
			STATION_ITEM_KEY,
			new BlockItem(STATION, new Item.Properties().setId(STATION_ITEM_KEY)));

	public static final BlockEntityType<StationBlockEntity> STATION_BLOCK_ENTITY = Registry.register(
			BuiltInRegistries.BLOCK_ENTITY_TYPE,
			ResourceKey.create(Registries.BLOCK_ENTITY_TYPE,
					Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "station")),
			new BlockEntityType<>(StationBlockEntity::new, Set.of(STATION)));

	private ModStation() {
	}

	/** Forces the static initializer (and thus the registry calls) to run. */
	public static void register() {
	}
}
