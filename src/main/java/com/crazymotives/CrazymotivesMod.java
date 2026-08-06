package com.crazymotives;

import com.crazymotives.block.ModBlocks;
import com.crazymotives.cart.ModCartItems;
import com.crazymotives.cart.ModCarts;
import com.crazymotives.config.CrazymotivesConfig;
import com.crazymotives.utility.ModUtility;
import net.fabricmc.api.ModInitializer;
import net.minecraft.core.dispenser.MinecartDispenseItemBehavior;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.block.DispenserBlock;
import net.fabricmc.fabric.api.creativetab.v1.CreativeModeTabEvents;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class CrazymotivesMod implements ModInitializer {
	public static final String MOD_ID = "crazymotives";
	public static final Logger LOGGER = LoggerFactory.getLogger(MOD_ID);

	@Override
	public void onInitialize() {
		// Config first: everything else reads its numbers from it.
		CrazymotivesConfig.load();

		// Force registration of the block, the entity type and the items.
		// The block has to come first, the BlockItem refers to it.
		ModBlocks.register();
		ModEntities.register();
		ModItems.register();
		ModCarts.register();
		ModCartItems.register();
		ModUtility.register();
		com.crazymotives.station.ModStation.register();
		com.crazymotives.junction.ModJunction.register();

		// Dispensers can place the golden minecart just like vanilla minecarts.
		DispenserBlock.registerBehavior(ModItems.GOLDEN_MINECART,
				new MinecartDispenseItemBehavior(ModEntities.GOLDEN_MINECART));

		// Dispenser behaviors for tiered minecarts
		DispenserBlock.registerBehavior(ModCartItems.WOODEN_MINECART,
				new MinecartDispenseItemBehavior(ModCarts.WOODEN_MINECART));
		DispenserBlock.registerBehavior(ModCartItems.DIAMOND_MINECART,
				new MinecartDispenseItemBehavior(ModCarts.DIAMOND_MINECART));
		DispenserBlock.registerBehavior(ModCartItems.NETHERITE_MINECART,
				new MinecartDispenseItemBehavior(ModCarts.NETHERITE_MINECART));

		// Put the golden minecart right after the vanilla minecart and the
		// high-speed rail right after the activator rail in the
		// "Tools & Utilities" creative tab.
		ResourceKey<net.minecraft.world.item.CreativeModeTab> toolsAndUtilities = ResourceKey.create(
				Registries.CREATIVE_MODE_TAB,
				Identifier.withDefaultNamespace("tools_and_utilities"));
		CreativeModeTabEvents.modifyOutputEvent(toolsAndUtilities)
				.register(output -> {
					output.insertAfter(Items.MINECART, ModItems.GOLDEN_MINECART);
					output.insertAfter(ModItems.GOLDEN_MINECART, ModCartItems.WOODEN_MINECART);
					output.insertAfter(ModCartItems.WOODEN_MINECART, ModCartItems.DIAMOND_MINECART);
					output.insertAfter(ModCartItems.DIAMOND_MINECART, ModCartItems.NETHERITE_MINECART);
					output.insertAfter(Items.ACTIVATOR_RAIL, ModItems.HIGH_SPEED_RAIL);
					output.insertAfter(ModItems.HIGH_SPEED_RAIL, ModUtility.BRAKE_RAIL_ITEM);
					output.insertAfter(ModUtility.BRAKE_RAIL_ITEM, ModUtility.BOOSTER_RAIL_ITEM);
					output.insertAfter(ModUtility.BOOSTER_RAIL_ITEM, ModUtility.SIGNAL_TOWER_ITEM);
					output.insertAfter(ModUtility.SIGNAL_TOWER_ITEM,
							com.crazymotives.junction.ModJunction.JUNCTION_RAIL_ITEM);
					output.insertAfter(com.crazymotives.junction.ModJunction.JUNCTION_RAIL_ITEM,
							com.crazymotives.station.ModStation.STATION_ITEM);
					output.insertAfter(com.crazymotives.station.ModStation.STATION_ITEM,
							com.crazymotives.junction.ModJunction.DESTINATION_TAG);
				});

		LOGGER.info("Crazymotives initialized - tiered minecarts (wooden 0.75x, diamond 8x, netherite 12x)!");
	}
}
