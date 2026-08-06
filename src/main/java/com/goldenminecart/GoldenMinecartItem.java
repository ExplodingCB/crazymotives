package com.goldenminecart;

import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.vehicle.minecart.AbstractMinecart;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.MinecartItem;

/**
 * The item that places a Golden Minecart on rails. Behaviour is identical to
 * the vanilla minecart item, but it spawns the golden entity instead.
 */
public class GoldenMinecartItem extends MinecartItem {
	public GoldenMinecartItem(EntityType<? extends AbstractMinecart> type, Item.Properties properties) {
		super(type, properties);
	}
}
