package com.goldenminecart;

import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.vehicle.minecart.Minecart;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;

/**
 * A golden minecart that moves 5x faster than a regular minecart.
 *
 * <p>Minecraft 26.2 delegates minecart speed to a {@code MinecartBehavior},
 * and the entity's {@link #getMaxSpeed(ServerLevel)} method is the single
 * place where both the classic and the new "minecart improvements" behaviors
 * read the maximum speed from. Multiplying it by 5 makes the cart 5x faster
 * on rails, off rails, and in water (the per-behavior water multiplier is
 * still applied on top).
 */
public class GoldenMinecart extends Minecart {

	/** 5x the speed of a normal minecart. */
	public static final double SPEED_MULTIPLIER = 5.0;

	public GoldenMinecart(EntityType<?> type, Level level) {
		super(type, level);
	}

	@Override
	protected double getMaxSpeed(ServerLevel level) {
		return super.getMaxSpeed(level) * SPEED_MULTIPLIER;
	}

	@Override
	protected Item getDropItem() {
		return ModItems.GOLDEN_MINECART;
	}

	@Override
	public ItemStack getPickResult() {
		return new ItemStack(ModItems.GOLDEN_MINECART);
	}
}
