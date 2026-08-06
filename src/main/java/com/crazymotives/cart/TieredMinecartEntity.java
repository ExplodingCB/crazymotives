package com.crazymotives.cart;

import com.crazymotives.speed.SpeedPipeline;
import com.crazymotives.speed.TieredMinecart;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.vehicle.minecart.Minecart;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;

/**
 * A minecart with a tier-dependent speed multiplier. Each tier is a separate
 * {@link EntityType}, but they share this single entity class. The tier is
 * determined from the entity type at runtime.
 */
public class TieredMinecartEntity extends Minecart implements TieredMinecart {

	public TieredMinecartEntity(EntityType<?> type, Level level) {
		super(type, level);
	}

	private CartTier cartTier() {
		EntityType<?> t = this.getType();
		if (t == ModCarts.WOODEN_MINECART) return CartTier.WOODEN;
		if (t == ModCarts.DIAMOND_MINECART) return CartTier.DIAMOND;
		if (t == ModCarts.NETHERITE_MINECART) return CartTier.NETHERITE;
		throw new IllegalStateException("Unknown tiered entity type: " + t);
	}

	@Override
	protected double getMaxSpeed(ServerLevel level) {
		return SpeedPipeline.maxSpeedFor(this, level, super.getMaxSpeed(level));
	}

	@Override
	protected Item getDropItem() {
		return cartTier().item();
	}

	@Override
	public ItemStack getPickResult() {
		return new ItemStack(cartTier().item());
	}

	@Override
	public double speedMultiplier() {
		return cartTier().speedMultiplier;
	}

	@Override
	public double maxBlocksPerTick() {
		return cartTier().maxBlocksPerTick;
	}
}
