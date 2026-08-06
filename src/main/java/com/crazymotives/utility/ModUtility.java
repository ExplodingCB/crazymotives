package com.crazymotives.utility;

import com.crazymotives.CrazymotivesMod;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLifecycleEvents;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerTickEvents;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLevelEvents;
import net.minecraft.core.Registry;
import net.minecraft.server.level.ServerLevel;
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
 * Registers the signal tower block and its block entity. Called from {@link CrazymotivesMod#onInitialize()}.
 */
public final class ModUtility {

	public static final ResourceKey<Block> SIGNAL_TOWER_KEY = ResourceKey.create(
			Registries.BLOCK,
			Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "signal_tower"));

	public static final ResourceKey<Item> SIGNAL_TOWER_ITEM_KEY = ResourceKey.create(
			Registries.ITEM,
			Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "signal_tower"));

	public static final ResourceKey<BlockEntityType<?>> SIGNAL_TOWER_BE_KEY = ResourceKey.create(
			Registries.BLOCK_ENTITY_TYPE,
			Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "signal_tower"));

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

	public static final Item SIGNAL_TOWER_ITEM = Registry.register(
			BuiltInRegistries.ITEM,
			SIGNAL_TOWER_ITEM_KEY,
			new BlockItem(SIGNAL_TOWER,
					new Item.Properties().setId(SIGNAL_TOWER_ITEM_KEY)));

	private ModUtility() {
	}

	/**
	 * Forces the static initializer (and thus all registry calls) to run, and
	 * installs the signal tower's chunk-ticket lifecycle hooks.
	 */
	public static void register() {
		// Safety net #1: sweep for tickets whose tower is gone, every 5 seconds.
		ServerTickEvents.END_LEVEL_TICK.register(level -> {
			if (level.getGameTime() % SignalTowerTickets.AUDIT_PERIOD_TICKS == 0) {
				SignalTowerTickets.audit(level);
			}
		});

		// Safety net #2: a world going away drops every ticket it handed out.
		ServerLevelEvents.UNLOAD.register((server, level) -> SignalTowerTickets.releaseAll(level));

		// Safety net #3: server shutdown. (The tickets are non-persistent anyway,
		// so even a kill -9 cannot leave anything in level.dat.)
		ServerLifecycleEvents.SERVER_STOPPING.register(server -> {
			for (ServerLevel level : server.getAllLevels()) {
				SignalTowerTickets.releaseAll(level);
			}
			SignalTowerTickets.forgetEverything();
		});
	}
}
