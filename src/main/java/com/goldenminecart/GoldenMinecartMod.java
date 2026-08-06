package com.goldenminecart;

import net.fabricmc.api.ModInitializer;
import net.minecraft.core.Registry;
import net.minecraft.core.dispenser.MinecartDispenseItemBehavior;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.block.DispenserBlock;
import net.fabricmc.fabric.api.creativetab.v1.CreativeModeTabEvents;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class GoldenMinecartMod implements ModInitializer {
	public static final String MOD_ID = "goldenminecart";
	public static final Logger LOGGER = LoggerFactory.getLogger(MOD_ID);

	@Override
	public void onInitialize() {
		// Force registration of the entity type and item.
		ModEntities.register();
		ModItems.register();

		// Dispensers can place the golden minecart just like vanilla minecarts.
		DispenserBlock.registerBehavior(ModItems.GOLDEN_MINECART,
				new MinecartDispenseItemBehavior(ModEntities.GOLDEN_MINECART));

		// Put the golden minecart right after the vanilla minecart in the
		// "Tools & Utilities" creative tab.
		CreativeModeTabEvents.modifyOutputEvent(ResourceKey.create(
						Registries.CREATIVE_MODE_TAB,
						Identifier.withDefaultNamespace("tools_and_utilities")))
				.register(output -> output.insertAfter(Items.MINECART, ModItems.GOLDEN_MINECART));

		LOGGER.info("Golden Minecart mod initialized - enjoy your 5x speed!");
	}
}
