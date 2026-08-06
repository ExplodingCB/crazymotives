package com.crazymotives.block;

import com.crazymotives.CrazymotivesMod;
import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockBehaviour;

public final class ModBlocks {
	public static final ResourceKey<Block> HIGH_SPEED_RAIL_KEY = ResourceKey.create(
			Registries.BLOCK,
			Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "high_speed_rail"));

	public static final Block HIGH_SPEED_RAIL = Registry.register(
			BuiltInRegistries.BLOCK,
			HIGH_SPEED_RAIL_KEY,
			new HighSpeedRailBlock(BlockBehaviour.Properties.ofFullCopy(Blocks.POWERED_RAIL)
					.setId(HIGH_SPEED_RAIL_KEY)));

	private ModBlocks() {
	}

	/** Forces the static initializer (and thus the registry call) to run. */
	public static void register() {
	}
}
