package com.crazymotives.cart;

import com.crazymotives.CrazymotivesMod;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.Identifier;
import net.minecraft.world.item.Item;

/**
 * Defines the available minecart tiers and their properties.
 */
public enum CartTier {
	WOODEN("wooden_minecart", 0.75, 1.5),
	DIAMOND("diamond_minecart", 8.0, 11.0),
	NETHERITE("netherite_minecart", 12.0, 14.0);

	public final String name;
	public final double speedMultiplier;
	/**
	 * Highest speed this tier can ever reach, in blocks/tick. Without a per-tier
	 * ceiling every cart clamps to the same global value on a high-speed rail and
	 * the expensive tiers are pointless.
	 */
	public final double maxBlocksPerTick;

	CartTier(String name, double speedMultiplier, double maxBlocksPerTick) {
		this.name = name;
		this.speedMultiplier = speedMultiplier;
		this.maxBlocksPerTick = maxBlocksPerTick;
	}

	/** Looks up the registered Item for this tier. Must be called after registry is frozen. */
	public Item item() {
		return BuiltInRegistries.ITEM.getValue(Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, this.name));
	}
}
