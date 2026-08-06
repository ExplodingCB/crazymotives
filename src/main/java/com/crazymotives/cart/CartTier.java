package com.crazymotives.cart;

import com.crazymotives.CrazymotivesMod;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.Identifier;
import net.minecraft.world.item.Item;

/**
 * Defines the available minecart tiers and their properties.
 */
public enum CartTier {
	WOODEN("wooden_minecart", 0.75),
	DIAMOND("diamond_minecart", 8.0),
	NETHERITE("netherite_minecart", 12.0);

	public final String name;
	public final double speedMultiplier;

	CartTier(String name, double speedMultiplier) {
		this.name = name;
		this.speedMultiplier = speedMultiplier;
	}

	/** Looks up the registered Item for this tier. Must be called after registry is frozen. */
	public Item item() {
		return BuiltInRegistries.ITEM.getValue(Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, this.name));
	}
}
