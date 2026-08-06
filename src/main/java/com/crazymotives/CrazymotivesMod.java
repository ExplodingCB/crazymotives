package com.crazymotives;

import com.crazymotives.block.ModBlocks;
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
		// Force registration of the block, the entity type and the items.
		// The block has to come first, the BlockItem refers to it.
		ModBlocks.register();
		ModEntities.register();
		ModItems.register();

		// Dispensers can place the golden minecart just like vanilla minecarts.
		DispenserBlock.registerBehavior(ModItems.GOLDEN_MINECART,
				new MinecartDispenseItemBehavior(ModEntities.GOLDEN_MINECART));

		// Put the golden minecart right after the vanilla minecart and the
		// high-speed rail right after the activator rail in the
		// "Tools & Utilities" creative tab.
		ResourceKey<net.minecraft.world.item.CreativeModeTab> toolsAndUtilities = ResourceKey.create(
				Registries.CREATIVE_MODE_TAB,
				Identifier.withDefaultNamespace("tools_and_utilities"));
		CreativeModeTabEvents.modifyOutputEvent(toolsAndUtilities)
				.register(output -> {
					output.insertAfter(Items.MINECART, ModItems.GOLDEN_MINECART);
					output.insertAfter(Items.ACTIVATOR_RAIL, ModItems.HIGH_SPEED_RAIL);
				});

		LOGGER.info("Golden Minecart mod initialized - enjoy your 5x speed (20x on high-speed rails)!");
	}
}
